"""Application orchestrator — wires together all components."""

import logging

from dracarys.brain.engine import LLMEngine
from dracarys.brain.intent import IntentClassifier
from dracarys.brain.voice import VoiceManager
from dracarys.memory.brand import BrandManager
from dracarys.memory.analytics import AnalyticsTracker
from dracarys.memory.store import MemoryStore
from dracarys.security.auth import AuthManager
from dracarys.security.encryption import CredentialManager
from dracarys.skills.content_writer import ContentWriter
from dracarys.utils.config import load_config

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

        # Brain
        self.brand_manager = BrandManager(self.store)
        self.intent_classifier = IntentClassifier(self.engine)
        self.voice_manager = VoiceManager(self.engine, self.brand_manager)

        # Skills
        self.content_writer = ContentWriter(self.engine)

        # Analytics
        self.analytics = AnalyticsTracker(self.store)

        # Security
        self.auth = AuthManager(
            self.store,
            allowed_users=self.config.get("security", {}).get("allowed_telegram_users"),
        )

    async def initialize(self):
        """Initialize all async components."""
        await self.store.initialize()
        await self.auth.initialize()
        logger.info("Dracarys initialized")

    async def shutdown(self):
        """Clean shutdown."""
        await self.store.close()
        logger.info("Dracarys shut down")

    async def handle_message(self, user_id: int, text: str, images: list[str] | None = None) -> dict:
        """Process a user message and return the response.

        This is the main entry point for the Telegram gateway to call.

        Returns:
            {
                "type": "drafts" | "text" | "error",
                "content": str | dict,
                "drafts": dict | None,  # per-platform drafts if type is "drafts"
            }
        """
        # Auth check
        if not self.auth.is_authorized(user_id):
            return {"type": "error", "content": "Unauthorized. This dragon doesn't know you."}

        # Store conversation
        await self.store.add_message("user", text)

        # Classify intent
        intent = self.intent_classifier.classify_simple(text)

        # If images are attached, treat as a post regardless of text intent
        if images:
            intent = intent  # Could override to POST, but let classifier decide

        brand = await self.brand_manager.get_profile()

        if intent.value == "POST" or images:
            return await self._handle_post(text, images, brand)
        elif intent.value == "QUESTION":
            return await self._handle_question(text, brand)
        elif intent.value == "AUTO":
            return await self._handle_auto(text)
        else:
            return await self._handle_chat(text, brand)

    async def _handle_post(self, text: str, images: list[str] | None, brand: dict | None) -> dict:
        """Generate content drafts for all platforms."""
        context = {
            "input": text,
            "brand": brand or {"name": "my brand", "description": ""},
            "images": images,
            "history": await self.store.get_recent_posts(limit=5),
        }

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
        """Answer a question about performance or strategy."""
        summary = await self.analytics.get_summary()
        from dracarys.brain.prompts import SYSTEM_PROMPT
        response = await self.engine.generate(
            system_prompt=SYSTEM_PROMPT,
            user_message=f"The user is asking about their social media performance. Here's the data:\n{summary}\n\nUser question: {text}",
        )
        await self.store.add_message("assistant", response)
        return {"type": "text", "content": response}

    async def _handle_auto(self, text: str) -> dict:
        """Enable auto-post mode."""
        await self.store.set_preference("approval_mode", "auto")
        response = (
            "Got it. I'll post daily across all platforms using your "
            "recent photos and our established voice. I'll send you a summary "
            "Friday evening. If anything needs your eye, I'll flag it. "
            "Otherwise — fire at will."
        )
        await self.store.add_message("assistant", response)
        return {"type": "text", "content": response}

    async def _handle_chat(self, text: str, brand: dict | None) -> dict:
        """General conversation."""
        from dracarys.brain.prompts import SYSTEM_PROMPT
        history = await self.store.get_conversation_history(limit=10)
        history_text = "\n".join(f"{m['role']}: {m['content']}" for m in history)

        response = await self.engine.generate(
            system_prompt=SYSTEM_PROMPT,
            user_message=f"Conversation so far:\n{history_text}\n\nUser: {text}",
        )
        await self.store.add_message("assistant", response)
        return {"type": "text", "content": response}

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
