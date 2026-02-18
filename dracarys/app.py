"""Application orchestrator — wires together all components."""

import json
import logging
import os

from dracarys.brain.engine import LLMEngine
from dracarys.brain.intent import IntentClassifier
from dracarys.brain.voice import VoiceManager
from dracarys.memory.brand import BrandManager
from dracarys.memory.analytics import AnalyticsTracker
from dracarys.memory.store import MemoryStore
from dracarys.platforms.oauth import OAuthManager
from dracarys.platforms.x_twitter import XTwitterAdapter
from dracarys.platforms.linkedin import LinkedInAdapter
from dracarys.platforms.instagram import InstagramAdapter
from dracarys.platforms.tiktok import TikTokAdapter
from dracarys.security.auth import AuthManager
from dracarys.security.encryption import CredentialManager
from dracarys.skills.analytics_reporter import AnalyticsReporter
from dracarys.skills.content_writer import ContentWriter
from dracarys.skills.hashtag_researcher import HashtagResearcher
from dracarys.skills.image_generator import ImageGenerator
from dracarys.skills.scheduler import PostScheduler
from dracarys.skills.trend_watcher import TrendWatcher
from dracarys.utils.config import load_config
from dracarys.utils.media import optimize_image_for_platform

logger = logging.getLogger(__name__)


class Dracarys:
    """Main application class that initializes and connects all components."""

    def __init__(self, config_path: str = "config.yaml"):
        self.config = load_config(config_path)

        # Core components
        self.store = MemoryStore(db_path=self.config.get("db_path", "data/dracarys.db"))
        self.engine = LLMEngine(self.config["llm"])
        self.credentials = CredentialManager(
            key=self.config.get("security", {}).get("encryption_key")
        )

        # OAuth
        callback_url = self.config.get("oauth", {}).get(
            "callback_base_url", "http://localhost:8080"
        )
        self.oauth_manager = OAuthManager(callback_base_url=callback_url)

        # Brain
        self.brand_manager = BrandManager(self.store)
        self.intent_classifier = IntentClassifier(self.engine)
        self.voice_manager = VoiceManager(self.engine, self.brand_manager)

        # Skills
        self.content_writer = ContentWriter(self.engine)
        self.hashtag_researcher = HashtagResearcher(self.engine)
        self.image_generator = ImageGenerator(self.config)
        self.trend_watcher = TrendWatcher(self.engine, self.store)
        self.scheduler = PostScheduler()

        # Analytics
        self.analytics = AnalyticsTracker(self.store)
        self.analytics_reporter = AnalyticsReporter(self.engine, self.analytics)

        # Security
        self.auth = AuthManager(
            self.store,
            allowed_users=self.config.get("security", {}).get("allowed_telegram_users"),
        )

        # Platform adapters
        self.platform_adapters = self._init_platform_adapters()

    def _init_platform_adapters(self) -> dict:
        """Initialize platform adapters from config."""
        adapters = {}
        platform_config = self.config.get("platforms", {})

        # X (Twitter)
        x_conf = platform_config.get("x", {})
        x_client_id = x_conf.get("client_id") or os.getenv("X_CLIENT_ID", "")
        x_client_secret = x_conf.get("client_secret") or os.getenv("X_CLIENT_SECRET", "")
        if x_client_id:
            adapters["x"] = XTwitterAdapter(client_id=x_client_id, client_secret=x_client_secret)
            logger.info("X (Twitter) adapter initialized")

        # LinkedIn
        li_conf = platform_config.get("linkedin", {})
        li_client_id = li_conf.get("client_id") or os.getenv("LINKEDIN_CLIENT_ID", "")
        li_client_secret = li_conf.get("client_secret") or os.getenv("LINKEDIN_CLIENT_SECRET", "")
        if li_client_id:
            adapters["linkedin"] = LinkedInAdapter(client_id=li_client_id, client_secret=li_client_secret)
            logger.info("LinkedIn adapter initialized")

        # Instagram
        ig_conf = platform_config.get("instagram", {})
        ig_app_id = ig_conf.get("app_id") or os.getenv("FACEBOOK_APP_ID", "")
        ig_app_secret = ig_conf.get("app_secret") or os.getenv("FACEBOOK_APP_SECRET", "")
        if ig_app_id:
            adapters["instagram"] = InstagramAdapter(app_id=ig_app_id, app_secret=ig_app_secret)
            logger.info("Instagram adapter initialized")

        # TikTok
        tt_conf = platform_config.get("tiktok", {})
        tt_client_key = tt_conf.get("client_key") or os.getenv("TIKTOK_CLIENT_KEY", "")
        tt_client_secret = tt_conf.get("client_secret") or os.getenv("TIKTOK_CLIENT_SECRET", "")
        if tt_client_key:
            adapters["tiktok"] = TikTokAdapter(client_key=tt_client_key, client_secret=tt_client_secret)
            logger.info("TikTok adapter initialized")

        return adapters

    async def initialize(self):
        """Initialize all async components."""
        await self.store.initialize()
        await self.auth.initialize()

        # Load stored credentials for connected platforms
        await self._load_platform_credentials()

        # Wire analytics to platform adapters for engagement polling
        self.analytics.wire(self.platform_adapters)

        # Wire and start the scheduler
        self.scheduler.wire(self)
        self.scheduler.start()
        await self.scheduler.restore_scheduled_posts()

        # Re-enable auto-post if it was active before restart
        if await self.scheduler.is_auto_post_enabled():
            tz = self.config.get("preferences", {}).get("timezone", "America/Chicago")
            await self.scheduler.enable_auto_post(timezone=tz)
            logger.info("Auto-post mode restored from previous session")

        logger.info("Dracarys initialized with %d platform adapters", len(self.platform_adapters))

    async def _load_platform_credentials(self):
        """Load and authenticate stored platform credentials."""
        stored_platforms = await self.store.get_active_platforms()
        for p in stored_platforms:
            platform = p["platform"]
            adapter = self.platform_adapters.get(platform)
            if not adapter:
                continue
            try:
                creds_json = self.credentials.decrypt(p["credentials"])
                creds = json.loads(creds_json)
                ok = await adapter.authenticate(creds)
                if ok:
                    logger.info("Platform %s: credentials loaded and authenticated", platform)
                else:
                    logger.warning("Platform %s: credentials loaded but authentication failed", platform)
            except Exception:
                logger.exception("Failed to load credentials for %s", platform)

    async def shutdown(self):
        """Clean shutdown."""
        self.scheduler.stop()
        await self.store.close()
        logger.info("Dracarys shut down")

    # --- Connected platforms helper ---

    async def get_connected_platforms(self) -> list[str]:
        """Return list of platform names that are connected and authenticated."""
        stored = await self.store.get_active_platforms()
        return [p["platform"] for p in stored if p["platform"] in self.platform_adapters]

    # --- Message handling ---

    async def handle_message(self, user_id: int | str, text: str, images: list[str] | None = None) -> dict:
        """Process a user message and return the response."""
        if not self.auth.is_authorized(user_id):
            return {"type": "error", "content": "Unauthorized. This dragon doesn't know you."}

        await self.store.add_message("user", text)

        intent = self.intent_classifier.classify_simple(text)

        brand = await self.brand_manager.get_profile()

        if intent.value == "POST" or images:
            return await self._handle_post(text, images, brand)
        elif intent.value == "SCHEDULE":
            return await self._handle_schedule(text, images, brand)
        elif intent.value == "IMAGE_GENERATE":
            return await self._handle_image_generate(text, brand)
        elif intent.value == "QUESTION":
            return await self._handle_question(text, brand)
        elif intent.value == "AUTO":
            return await self._handle_auto(text)
        else:
            return await self._handle_chat(text, brand)

    async def _build_content_context(self, text: str, images: list[str] | None, brand: dict | None) -> dict:
        """Build the context dict for content generation with voice data."""
        voice_context = await self.voice_manager.get_voice_context()
        example_posts = await self.voice_manager.get_example_posts_text(limit=5)
        return {
            "input": text,
            "brand": brand or {"name": "my brand", "description": ""},
            "images": images,
            "history": await self.store.get_recent_posts(limit=5),
            "voice_context": voice_context,
            "example_posts": example_posts,
        }

    async def _handle_post(self, text: str, images: list[str] | None, brand: dict | None) -> dict:
        """Generate content drafts for all platforms."""
        context = await self._build_content_context(text, images, brand)

        result = await self.content_writer.execute(context)

        if result["status"] == "success":
            response_text = self._format_drafts(result["result"])
            await self.store.add_message("assistant", response_text)
            return {
                "type": "drafts",
                "content": response_text,
                "drafts": result["result"],
            }
        else:
            return {"type": "error", "content": f"Failed to generate content: {result['message']}"}

    async def _handle_question(self, text: str, brand: dict | None) -> dict:
        result = await self.analytics_reporter.execute({
            "question": text,
            "days": 7,
            "poll_first": True,
        })
        if result["status"] == "success":
            response = result["result"]
        else:
            # Fallback to basic summary
            summary = await self.analytics.get_summary()
            from dracarys.brain.prompts import SYSTEM_PROMPT
            response = await self.engine.generate(
                system_prompt=SYSTEM_PROMPT,
                user_message=f"The user is asking about their social media performance. Here's the data:\n{summary}\n\nUser question: {text}",
            )
        await self.store.add_message("assistant", response)
        return {"type": "text", "content": response}

    async def _handle_schedule(self, text: str, images: list[str] | None, brand: dict | None) -> dict:
        """Generate drafts and return them for scheduling (time parsed by gateway)."""
        context = await self._build_content_context(text, images, brand)

        result = await self.content_writer.execute(context)

        if result["status"] == "success":
            response_text = self._format_drafts(result["result"])
            response_text = response_text.replace(
                'Say "go" to post all, or tell me what to change.',
                'Say "go" to schedule these, or tell me what to change.',
            )
            await self.store.add_message("assistant", response_text)
            return {
                "type": "schedule_drafts",
                "content": response_text,
                "drafts": result["result"],
                "original_message": text,
            }
        else:
            return {"type": "error", "content": f"Failed to generate content: {result['message']}"}

    async def _handle_image_generate(self, text: str, brand: dict | None) -> dict:
        """Generate an AI image and then create posts with it."""
        if not self.image_generator.is_available():
            provider = self.image_generator.provider
            if provider == "dalle":
                msg = "DALL-E image generation requires OPENAI_API_KEY. Set it in .env."
            else:
                msg = (
                    "Local image generation requires diffusers and torch. "
                    "Install with: pip install diffusers torch\n"
                    "Or set image_generation.provider = 'dalle' in config."
                )
            return {"type": "text", "content": msg}

        result = await self.image_generator.execute({"prompt": text})

        if result["status"] != "success":
            return {"type": "error", "content": f"Image generation failed: {result['message']}"}

        image_path = result["result"]

        # Save to media library
        await self.store.save_media(image_path, "image", description=text, tags=["ai-generated"])

        # Generate posts with the image
        post_result = await self._handle_post(text, [image_path], brand)
        # Attach the generated image path so the gateway can show it
        post_result["generated_image"] = image_path
        return post_result

    async def _handle_auto(self, text: str) -> dict:
        await self.store.set_preference("approval_mode", "auto")
        tz = self.config.get("preferences", {}).get("timezone", "America/Chicago")
        await self.scheduler.enable_auto_post(timezone=tz)
        response = (
            "Got it. Auto-post mode is ON. I'll generate content daily "
            "and post at your preferred times. I'll send you a summary "
            "each evening. If anything needs your eye, I'll flag it. "
            "Otherwise — fire at will."
        )
        await self.store.add_message("assistant", response)
        return {"type": "text", "content": response}

    async def _handle_chat(self, text: str, brand: dict | None) -> dict:
        from dracarys.brain.prompts import SYSTEM_PROMPT
        history = await self.store.get_conversation_history(limit=10)
        history_text = "\n".join(f"{m['role']}: {m['content']}" for m in history)

        response = await self.engine.generate(
            system_prompt=SYSTEM_PROMPT,
            user_message=f"Conversation so far:\n{history_text}\n\nUser: {text}",
        )
        await self.store.add_message("assistant", response)
        return {"type": "text", "content": response}

    # --- Publishing ---

    async def publish_single(self, platform: str, content: str, media_path: str | None = None) -> dict:
        """Publish a single post to one platform. Used by the scheduler."""
        adapter = self.platform_adapters.get(platform)
        connected = await self.get_connected_platforms()
        if not adapter or platform not in connected:
            return {"status": "draft", "message": "Platform not connected"}

        optimized_media = None
        if media_path:
            try:
                optimized_media = optimize_image_for_platform(media_path, platform)
            except Exception:
                logger.exception("Image optimization failed for %s", platform)
                optimized_media = media_path

        try:
            if optimized_media:
                result = await adapter.post_image(content, optimized_media)
            else:
                result = await adapter.post_text(content)
            return result
        except Exception as e:
            logger.exception("Failed to publish to %s", platform)
            return {"status": "error", "message": str(e)}

    async def publish_to_platforms(self, drafts: dict, media_path: str | None = None) -> dict:
        """Publish approved drafts to all connected platforms.

        Returns per-platform results.
        """
        connected = await self.get_connected_platforms()
        results = {}

        for platform, content in drafts.items():
            if platform == "raw":
                continue

            adapter = self.platform_adapters.get(platform)
            if not adapter or platform not in connected:
                # Store as draft but don't publish
                post_id = await self.store.save_post(
                    platform=platform, content=content,
                    media_path=media_path, status="draft",
                )
                results[platform] = {"status": "draft", "message": "Platform not connected"}
                continue

            # Optimize media for this platform if we have an image
            optimized_media = None
            if media_path:
                try:
                    optimized_media = optimize_image_for_platform(media_path, platform)
                except Exception:
                    logger.exception("Image optimization failed for %s", platform)
                    optimized_media = media_path

            # Post through the adapter
            try:
                if optimized_media:
                    result = await adapter.post_image(content, optimized_media)
                else:
                    result = await adapter.post_text(content)

                # Save to database
                status = "posted" if result.get("status") == "posted" else "failed"
                post_id = await self.store.save_post(
                    platform=platform, content=content,
                    media_path=media_path, status=status,
                )

                results[platform] = result
                logger.info("Published to %s: %s", platform, result.get("status"))
            except Exception as e:
                logger.exception("Failed to publish to %s", platform)
                await self.store.save_post(
                    platform=platform, content=content,
                    media_path=media_path, status="failed",
                )
                results[platform] = {"status": "error", "message": str(e)}

        # Trigger voice refinement check after successful publishes
        posted_count = sum(1 for r in results.values() if r.get("status") == "posted")
        if posted_count > 0:
            try:
                await self.voice_manager.maybe_refine()
            except Exception:
                logger.debug("Voice refinement check failed (non-critical)", exc_info=True)

        return results

    def _format_drafts(self, drafts: dict) -> str:
        """Format multi-platform drafts for display in Telegram."""
        if "raw" in drafts:
            return drafts["raw"]

        platform_labels = {
            "instagram": "Instagram",
            "x": "X (Twitter)",
            "linkedin": "LinkedIn",
            "tiktok": "TikTok",
        }

        lines = ["Here's what I've got:\n"]
        for platform, content in drafts.items():
            label = platform_labels.get(platform, platform)
            lines.append(f"--- {label} ---")
            lines.append(content)
            lines.append("")

        lines.append('Say "go" to post all, or tell me what to change.')
        return "\n".join(lines)
