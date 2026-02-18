"""WhatsApp Business Cloud API gateway for Dracarys.

Provides the same command-and-control interface as the Telegram gateway,
using WhatsApp webhooks for incoming messages and the Graph API for replies.
Users can control Dracarys from either Telegram or WhatsApp (or both).
"""

import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"
MEDIA_DIR = "data/media"


class WhatsAppGateway:
    """Handles WhatsApp Business Cloud API communication."""

    def __init__(self, app):
        # Import here to avoid circular import at module level
        self.app = app
        self._access_token: str = ""
        self._phone_number_id: str = ""
        self._app_secret: str = ""
        self._verify_token: str = ""
        # Per-user state keyed by phone number (mirrors Telegram context.user_data)
        self._user_state: dict[str, dict] = {}
        self._http: httpx.AsyncClient | None = None

    def configure(self, config: dict):
        """Load WhatsApp credentials from config/env."""
        wa_config = config.get("whatsapp", {})
        self._access_token = (
            wa_config.get("access_token") or os.getenv("WHATSAPP_ACCESS_TOKEN", "")
        )
        self._phone_number_id = (
            wa_config.get("phone_number_id") or os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
        )
        self._app_secret = (
            wa_config.get("app_secret") or os.getenv("WHATSAPP_APP_SECRET", "")
        )
        self._verify_token = (
            wa_config.get("verify_token") or os.getenv("WHATSAPP_VERIFY_TOKEN", "dracarys_verify")
        )

    @property
    def is_configured(self) -> bool:
        return bool(self._access_token and self._phone_number_id)

    async def start(self):
        """Initialize the HTTP client."""
        self._http = httpx.AsyncClient(
            timeout=30.0,
            headers={
                "Authorization": f"Bearer {self._access_token}",
                "Content-Type": "application/json",
            },
        )
        logger.info("WhatsApp gateway started (phone_number_id=%s)", self._phone_number_id)

    async def stop(self):
        """Shutdown the HTTP client."""
        if self._http:
            await self._http.aclose()

    # --- State management ---

    def _get_state(self, phone: str) -> dict:
        if phone not in self._user_state:
            self._user_state[phone] = {}
        return self._user_state[phone]

    # --- Webhook verification ---

    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None:
        """Verify the webhook subscription request.

        Returns the challenge string if valid, None otherwise.
        """
        if mode == "subscribe" and token == self._verify_token:
            logger.info("WhatsApp webhook verified")
            return challenge
        logger.warning("WhatsApp webhook verification failed (mode=%s)", mode)
        return None

    def verify_signature(self, body: bytes, signature: str) -> bool:
        """Verify the X-Hub-Signature-256 header."""
        if not self._app_secret:
            return True  # Skip if no secret configured (dev mode)
        expected = "sha256=" + hmac.new(
            self._app_secret.encode(), body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    # --- Incoming webhook processing ---

    async def handle_webhook(self, payload: dict):
        """Process incoming WhatsApp webhook payload."""
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                for message in messages:
                    phone = message.get("from", "")
                    msg_type = message.get("type", "")
                    try:
                        if msg_type == "text":
                            text = message.get("text", {}).get("body", "")
                            await self._handle_text(phone, text)
                        elif msg_type == "image":
                            info = message.get("image", {})
                            caption = info.get("caption", "Create posts for this photo")
                            await self._handle_image(phone, info.get("id", ""), caption)
                        elif msg_type == "video":
                            info = message.get("video", {})
                            caption = info.get("caption", "Create posts for this video")
                            await self._handle_video(phone, info.get("id", ""), caption)
                        elif msg_type == "interactive":
                            interactive = message.get("interactive", {})
                            if interactive.get("type") == "button_reply":
                                button_id = interactive["button_reply"]["id"]
                                await self._handle_button(phone, button_id)
                    except Exception:
                        logger.exception("Error handling WhatsApp message from %s", phone)
                        await self.send_text(phone, "Something went wrong. Try again.")

    # --- Text message handler ---

    async def _handle_text(self, phone: str, text: str):
        state = self._get_state(phone)
        await self.app.auth.auto_authorize_first_user(phone)

        # Store WhatsApp phone for scheduler notifications
        stored_phone = await self.app.store.get_preference("whatsapp_phone")
        if not stored_phone:
            await self.app.store.set_preference("whatsapp_phone", phone)

        # Onboarding flow
        if state.get("onboarding_state") is not None:
            await self._handle_onboarding_step(phone, text, state)
            return

        # Check if brand exists; if not, start onboarding
        brand = await self.app.brand_manager.get_profile()
        if not brand and not state.get("onboarding_started"):
            state["onboarding_state"] = "BRAND_NAME"
            state["onboarding_started"] = True
            from dracarys.brain.prompts import ONBOARDING_GREETING
            await self.send_text(phone, ONBOARDING_GREETING)
            return

        # Voice learning mode
        if state.get("voice_learning_mode"):
            await self._handle_voice_learning(phone, text, state)
            return

        # "go" approval shortcut
        pending_drafts = state.get("pending_drafts")
        pending_mode = state.get("pending_mode", "post")
        if pending_drafts and text.lower().strip() in (
            "go", "yes", "post", "send", "do it", "schedule"
        ):
            if pending_mode == "schedule":
                await self._schedule_drafts(phone, state, pending_drafts)
            else:
                await self._publish_drafts(phone, state, pending_drafts)
            return

        # Commands (text starting with /)
        if text.startswith("/"):
            await self._handle_command(phone, text, state)
            return

        # Regular message
        result = await self.app.handle_message(phone, text)
        await self._send_result(phone, result, state)

    # --- Command router ---

    async def _handle_command(self, phone: str, text: str, state: dict):
        parts = text.strip().split(maxsplit=1)
        command = parts[0].lower()
        args_text = parts[1] if len(parts) > 1 else ""

        if command == "/start":
            brand = await self.app.brand_manager.get_profile()
            if brand:
                await self.send_text(
                    phone,
                    f"Welcome back! I remember you — {brand['name']}. "
                    "Send me a photo, tell me what's happening, or just say \"post something\".\n\n"
                    "Commands: /status /autopost /analytics /scheduled /help",
                )
            else:
                state["onboarding_state"] = "BRAND_NAME"
                state["onboarding_started"] = True
                from dracarys.brain.prompts import ONBOARDING_GREETING
                await self.send_text(phone, ONBOARDING_GREETING)
        elif command == "/status":
            await self._cmd_status(phone)
        elif command == "/autopost":
            await self._cmd_autopost(phone)
        elif command == "/analytics":
            await self._cmd_analytics(phone)
        elif command == "/scheduled":
            await self._cmd_scheduled(phone)
        elif command == "/voice":
            await self._cmd_voice(phone, args_text, state)
        elif command == "/trends":
            await self._cmd_trends(phone)
        elif command == "/help":
            await self.send_text(
                phone,
                "Commands:\n"
                "/start — Start or restart setup\n"
                "/status — Show connected platforms\n"
                "/autopost — Toggle auto-post mode\n"
                "/analytics — Performance insights\n"
                "/scheduled — Pending scheduled posts\n"
                "/voice — Manage voice profile\n"
                "/trends — Content ideas & trends\n"
                "/help — This message\n\n"
                "Or just send me text/photos to create posts!",
            )
        else:
            await self.send_text(phone, f"Unknown command: {command}. Send /help for available commands.")

    # --- Command implementations (mirror bot.py) ---

    async def _cmd_status(self, phone: str):
        connected = await self.app.get_connected_platforms()
        all_platforms = ["x", "linkedin", "instagram", "tiktok"]
        labels = {
            "x": "X (Twitter)", "linkedin": "LinkedIn",
            "instagram": "Instagram", "tiktok": "TikTok",
        }
        lines = ["Platform status:\n"]
        for p in all_platforms:
            label = labels[p]
            if p in connected:
                lines.append(f"  {label}: Connected")
            elif p in self.app.platform_adapters:
                lines.append(f"  {label}: Configured but not connected")
            else:
                lines.append(f"  {label}: Not configured")
        auto_on = await self.app.scheduler.is_auto_post_enabled()
        lines.append(f"\nAuto-post: {'ON' if auto_on else 'OFF'}")
        pending = self.app.scheduler.get_pending_jobs()
        if pending:
            lines.append(f"Scheduled posts: {len(pending)}")
        await self.send_text(phone, "\n".join(lines))

    async def _cmd_autopost(self, phone: str):
        is_on = await self.app.scheduler.is_auto_post_enabled()
        if is_on:
            await self.app.scheduler.disable_auto_post()
            await self.send_text(
                phone, "Auto-post mode is now OFF. I'll wait for your instructions before posting."
            )
        else:
            await self.app.store.set_preference("whatsapp_phone", phone)
            self.app.scheduler.wire(
                self.app, whatsapp_gateway=self, whatsapp_phone=phone
            )
            tz = self.app.config.get("preferences", {}).get("timezone", "America/Chicago")
            await self.app.scheduler.enable_auto_post(timezone=tz)
            prefs = self.app.config.get("preferences", {})
            times = ", ".join(prefs.get("posting_times", ["10:00", "14:00", "18:00"]))
            await self.send_text(
                phone,
                f"Auto-post mode is now ON.\n\n"
                f"I'll generate content daily and post at: {times} ({tz}).\n"
                f"I'll send you a summary each evening at 9 PM.\n\n"
                f"Say /autopost again to turn it off.",
            )

    async def _cmd_analytics(self, phone: str):
        await self.send_text(phone, "Crunching the numbers...")
        result = await self.app.analytics_reporter.execute({
            "question": "Give me a full overview of my recent social media performance.",
            "days": 7,
            "poll_first": True,
        })
        if result["status"] == "success":
            await self.send_text(phone, result["result"])
        else:
            summary = await self.app.analytics.get_detailed_analytics(days=7)
            await self.send_text(phone, summary)

    async def _cmd_scheduled(self, phone: str):
        jobs = self.app.scheduler.get_pending_jobs()
        if not jobs:
            await self.send_text(phone, "No scheduled posts pending.")
            return
        lines = [f"Scheduled posts ({len(jobs)}):\n"]
        for job in jobs:
            args = job.get("args", [])
            platform = args[1] if len(args) > 1 else "?"
            content_preview = (
                (args[2][:60] + "...") if len(args) > 2 and len(args[2]) > 60
                else (args[2] if len(args) > 2 else "")
            )
            lines.append(f"  {platform} @ {job['next_run']}")
            if content_preview:
                lines.append(f"    {content_preview}")
        await self.send_text(phone, "\n".join(lines))

    async def _cmd_voice(self, phone: str, args_text: str, state: dict):
        if args_text.strip().lower() == "refresh":
            await self.send_text(phone, "Refreshing voice profile...")
            voice_attrs = await self.app.voice_manager.refresh()
            tone = voice_attrs.get("tone", "your style")
            await self.send_text(phone, f"Voice refreshed. Current tone: {tone}")
            return
        summary = await self.app.voice_manager.get_voice_summary()
        await self.send_text(
            phone,
            summary + "\n\n"
            "To teach me your voice, paste example posts as messages, then say \"done\".\n"
            "To refresh from all data: /voice refresh",
        )
        state["voice_learning_mode"] = True
        state.setdefault("voice_examples_pending", [])

    async def _cmd_trends(self, phone: str):
        await self.send_text(phone, "Scanning for trends and content ideas...")
        brand = await self.app.brand_manager.get_profile()
        summary = await self.app.trend_watcher.get_summary(brand)
        await self.send_text(phone, summary)

    # --- Voice learning (mirrors handlers.py) ---

    async def _handle_voice_learning(self, phone: str, text: str, state: dict):
        lower = text.strip().lower()
        if lower in ("done", "finish", "stop"):
            examples = state.pop("voice_examples_pending", [])
            state.pop("voice_learning_mode", None)
            if examples:
                await self.send_text(
                    phone, f"Analyzing {len(examples)} example{'s' if len(examples) > 1 else ''}..."
                )
                voice_attrs = await self.app.voice_manager.learn_from_examples(examples)
                tone = voice_attrs.get("tone", "your style")
                style = voice_attrs.get("style", "")
                style_note = f" ({style})" if style else ""
                await self.send_text(
                    phone,
                    f"Voice updated: {tone}{style_note}.\n"
                    "I'll use this style for all future posts.",
                )
            else:
                await self.send_text(phone, "No examples received. Voice profile unchanged.")
        elif lower == "cancel":
            state.pop("voice_examples_pending", None)
            state.pop("voice_learning_mode", None)
            await self.send_text(phone, "Voice learning cancelled.")
        else:
            state.setdefault("voice_examples_pending", []).append(text)
            count = len(state["voice_examples_pending"])
            await self.send_text(
                phone,
                f"Got it ({count} example{'s' if count > 1 else ''}). "
                "Send more, or say \"done\" to analyze.",
            )

    # --- Simplified onboarding (5 states) ---

    async def _handle_onboarding_step(self, phone: str, text: str, state: dict):
        step = state.get("onboarding_state")

        if step == "BRAND_NAME":
            state["user_name"] = text.strip()
            state["onboarding_state"] = "BRAND_DESCRIPTION"
            await self.send_text(
                phone,
                f"Good to meet you, {state['user_name']}. "
                "What's your business or brand about? Just tell me in your own words.",
            )

        elif step == "BRAND_DESCRIPTION":
            name = state.get("user_name", "your brand")
            await self.app.brand_manager.setup_brand(name, text.strip())
            state["onboarding_state"] = "VOICE_EXAMPLES"
            state["voice_examples"] = []
            await self.send_text(
                phone,
                "Love it. I already have ideas.\n\n"
                "Now, send me some example posts you've done before that you liked "
                "(just paste the text). This helps me learn your voice.\n\n"
                "Send as many as you want, then say \"done\". Or say \"skip\" to skip.",
            )

        elif step == "VOICE_EXAMPLES":
            lower = text.strip().lower()
            if lower in ("done", "skip", "finish"):
                examples = state.get("voice_examples", [])
                if examples:
                    voice_attrs = await self.app.voice_manager.learn_from_examples(examples)
                    tone = voice_attrs.get("tone", "your unique style")
                    await self.send_text(
                        phone,
                        f"Got it — I can see your style: {tone}.\n"
                        f"I've stored {len(examples)} example{'s' if len(examples) > 1 else ''}.",
                    )
                else:
                    await self.send_text(
                        phone,
                        "No worries — I'll learn your voice as you approve posts.",
                    )
                state["onboarding_state"] = "APPROVAL_MODE"
                await self.send_interactive_buttons(
                    phone,
                    "How do you want me to handle posting?",
                    [
                        {"id": "approval_always", "title": "Always ask first"},
                        {"id": "approval_auto", "title": "Auto-post"},
                        {"id": "approval_smart", "title": "Smart mode"},
                    ],
                )
            else:
                state.setdefault("voice_examples", []).append(text)
                count = len(state["voice_examples"])
                await self.send_text(
                    phone,
                    f"Got it ({count} example{'s' if count > 1 else ''}). "
                    "Send more, or say \"done\".",
                )

        elif step == "APPROVAL_MODE":
            # Text fallback if buttons aren't used
            mode_map = {
                "1": "always", "2": "auto", "3": "smart",
                "always": "always", "auto": "auto", "smart": "smart",
            }
            mode = mode_map.get(text.strip().lower(), "always")
            await self.app.store.set_preference("approval_mode", mode)
            state["onboarding_state"] = "POSTING_TIMES"
            await self.send_text(
                phone,
                "What times work best for posting? Send up to 3 times in 24h format, "
                "separated by commas.\n\n"
                "Example: 10:00, 14:00, 18:00\n\nOr say \"default\".",
            )

        elif step == "POSTING_TIMES":
            times = self._parse_posting_times(text)
            await self.app.store.set_preference("posting_times", json.dumps(times))
            # Complete onboarding
            state.pop("onboarding_state", None)
            state.pop("voice_examples", None)
            state.pop("user_name", None)
            state.pop("onboarding_started", None)
            times_display = ", ".join(times)
            connected = await self.app.get_connected_platforms()
            labels = {
                "x": "X (Twitter)", "linkedin": "LinkedIn",
                "instagram": "Instagram", "tiktok": "TikTok",
            }
            lines = [f"Posting times set to: {times_display}\n"]
            if connected:
                connected_names = [labels.get(p, p) for p in connected]
                lines.append(f"Connected platforms: {', '.join(connected_names)}")
            else:
                lines.append(
                    "No platforms connected yet — connect them via Telegram /start "
                    "or the web dashboard."
                )
            lines.append(
                "\nSetup complete! Here's what you can do:\n"
                "- Send me a photo or text to create posts\n"
                "- Say \"generate an image of...\" for AI images\n"
                "- Say \"schedule this for tomorrow at 10am\"\n"
                "- /autopost to toggle auto-post\n"
                "- /voice to teach me your writing style\n"
                "- /status to check connections\n"
                "- /help for all commands\n\n"
                "I'm ready. Send me something and let's make it happen."
            )
            await self.send_text(phone, "\n".join(lines))

    # --- Image handler ---

    async def _handle_image(self, phone: str, media_id: str, caption: str):
        state = self._get_state(phone)
        await self.app.auth.auto_authorize_first_user(phone)

        local_path = await self._download_media(media_id, "jpg")
        if not local_path:
            await self.send_text(phone, "Couldn't download that image. Try sending it again.")
            return

        await self.app.store.save_media(local_path, "image", description=caption)
        result = await self.app.handle_message(phone, caption, images=[local_path])

        if result["type"] == "drafts":
            state["pending_drafts"] = result.get("drafts", {})
            state["pending_media"] = local_path
            state["pending_mode"] = "post"
            await self.send_text(phone, result["content"])
            await self._send_approval_buttons(phone)
        else:
            await self.send_text(phone, result.get("content", ""))

    # --- Video handler ---

    async def _handle_video(self, phone: str, media_id: str, caption: str):
        state = self._get_state(phone)
        await self.app.auth.auto_authorize_first_user(phone)

        local_path = await self._download_media(media_id, "mp4")
        if not local_path:
            await self.send_text(phone, "Couldn't download that video. Try sending it again.")
            return

        await self.app.store.save_media(local_path, "video", description=caption)
        result = await self.app.handle_message(phone, caption, images=[local_path])

        if result["type"] == "drafts":
            state["pending_drafts"] = result.get("drafts", {})
            state["pending_media"] = local_path
            state["pending_mode"] = "post"
            await self.send_text(phone, result["content"])
            await self._send_approval_buttons(phone)
        else:
            await self.send_text(phone, result.get("content", ""))

    # --- Button press handler ---

    async def _handle_button(self, phone: str, button_id: str):
        state = self._get_state(phone)

        # Onboarding buttons
        if button_id.startswith("approval_"):
            if state.get("onboarding_state") == "APPROVAL_MODE":
                mode = button_id.replace("approval_", "")
                await self.app.store.set_preference("approval_mode", mode)
                state["onboarding_state"] = "POSTING_TIMES"
                await self.send_text(
                    phone,
                    "What times work best for posting? Send up to 3 times in 24h format, "
                    "separated by commas.\n\nExample: 10:00, 14:00, 18:00\n\nOr say \"default\".",
                )
                return

        # Approval flow buttons
        pending_drafts = state.get("pending_drafts")
        if button_id == "approve" and pending_drafts:
            pending_mode = state.get("pending_mode", "post")
            if pending_mode == "schedule":
                await self._schedule_drafts(phone, state, pending_drafts)
            else:
                await self._publish_drafts(phone, state, pending_drafts)
        elif button_id == "edit":
            await self.send_text(phone, "Tell me what to change and I'll regenerate.")
        elif button_id == "cancel":
            state.pop("pending_drafts", None)
            state.pop("pending_media", None)
            state.pop("pending_mode", None)
            state.pop("schedule_original_message", None)
            await self.send_text(phone, "Cancelled. The drafts have been discarded.")

    # --- Send result from app.handle_message() ---

    async def _send_result(self, phone: str, result: dict, state: dict):
        if result["type"] == "drafts":
            state["pending_drafts"] = result.get("drafts", {})
            state["pending_mode"] = "post"
            generated_image = result.get("generated_image")
            if generated_image and os.path.exists(generated_image):
                state["pending_media"] = generated_image
            await self.send_text(phone, result["content"])
            await self._send_approval_buttons(phone)
        elif result["type"] == "schedule_drafts":
            state["pending_drafts"] = result.get("drafts", {})
            state["pending_mode"] = "schedule"
            state["schedule_original_message"] = result.get("original_message", "")
            await self.send_text(phone, result["content"])
            await self._send_approval_buttons(phone)
        elif result["type"] == "error":
            await self.send_text(phone, f"Error: {result['content']}")
        else:
            await self.send_text(phone, result["content"])

    # --- Publish / Schedule (mirrors handlers.py) ---

    async def _publish_drafts(self, phone: str, state: dict, drafts: dict):
        media_path = state.get("pending_media")
        await self.send_text(phone, "Posting to your platforms...")
        results = await self.app.publish_to_platforms(drafts, media_path)

        state.pop("pending_drafts", None)
        state.pop("pending_media", None)
        state.pop("pending_mode", None)

        lines = []
        posted = [p for p, r in results.items() if r.get("status") == "posted"]
        saved = [p for p, r in results.items() if r.get("status") == "draft"]
        failed = [p for p, r in results.items() if r.get("status") not in ("posted", "draft")]

        if posted:
            lines.append(f"Posted to: {', '.join(posted)}")
        if saved:
            lines.append(f"Saved as draft (not connected): {', '.join(saved)}")
        if failed:
            lines.append(f"Failed: {', '.join(failed)}")

        if not results:
            for platform, content in drafts.items():
                if platform == "raw":
                    continue
                await self.app.store.save_post(
                    platform=platform, content=content,
                    media_path=media_path, status="draft",
                )
            lines.append("Drafts saved. Connect your platforms to start posting.")

        reply = "Done. " + " | ".join(lines) if lines else "Done."
        await self.send_text(phone, reply)

    async def _schedule_drafts(self, phone: str, state: dict, drafts: dict):
        from dracarys.gateway.handlers import _parse_schedule_time

        media_path = state.get("pending_media")
        original_message = state.get("schedule_original_message", "")

        publish_at = _parse_schedule_time(original_message)
        if not publish_at:
            publish_at = datetime.utcnow() + timedelta(hours=1)

        await self.send_text(
            phone, f"Scheduling for {publish_at.strftime('%Y-%m-%d %H:%M')} UTC..."
        )

        scheduled_count = 0
        for platform, content in drafts.items():
            if platform == "raw":
                continue
            await self.app.scheduler.schedule_post(
                platform=platform, content=content,
                publish_at=publish_at, media_path=media_path,
            )
            scheduled_count += 1

        state.pop("pending_drafts", None)
        state.pop("pending_media", None)
        state.pop("pending_mode", None)
        state.pop("schedule_original_message", None)

        await self.send_text(
            phone,
            f"Scheduled {scheduled_count} posts for "
            f"{publish_at.strftime('%Y-%m-%d %H:%M')} UTC. "
            f"Use /scheduled to see pending posts.",
        )

    # --- Approval buttons ---

    async def _send_approval_buttons(self, phone: str):
        await self.send_interactive_buttons(
            phone,
            'Say "go" to post, or tap a button:',
            [
                {"id": "approve", "title": "Go"},
                {"id": "edit", "title": "Edit"},
                {"id": "cancel", "title": "Cancel"},
            ],
        )

    # --- WhatsApp API: send text ---

    async def send_text(self, to: str, body: str):
        """Send a text message via WhatsApp Cloud API."""
        chunks = self._split_message(body, max_len=4096)
        for chunk in chunks:
            payload = {
                "messaging_product": "whatsapp",
                "to": to,
                "type": "text",
                "text": {"body": chunk},
            }
            url = f"{GRAPH_API_BASE}/{self._phone_number_id}/messages"
            try:
                resp = await self._http.post(url, json=payload)
                resp.raise_for_status()
            except Exception:
                logger.exception("Failed to send WhatsApp text to %s", to)

    # --- WhatsApp API: send interactive buttons ---

    async def send_interactive_buttons(self, to: str, body_text: str, buttons: list[dict]):
        """Send an interactive button message (max 3 buttons, title max 20 chars)."""
        wa_buttons = [
            {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
            for b in buttons[:3]
        ]
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body_text},
                "action": {"buttons": wa_buttons},
            },
        }
        url = f"{GRAPH_API_BASE}/{self._phone_number_id}/messages"
        try:
            resp = await self._http.post(url, json=payload)
            resp.raise_for_status()
        except Exception:
            logger.exception("Failed to send WhatsApp buttons to %s", to)

    # --- WhatsApp API: send image ---

    async def send_image(self, to: str, image_path: str, caption: str = ""):
        """Upload and send an image via WhatsApp Cloud API."""
        try:
            # Step 1: Upload media
            upload_url = f"{GRAPH_API_BASE}/{self._phone_number_id}/media"
            with open(image_path, "rb") as f:
                files = {"file": (os.path.basename(image_path), f, "image/jpeg")}
                upload_resp = await self._http.post(
                    upload_url,
                    data={"messaging_product": "whatsapp", "type": "image/jpeg"},
                    files=files,
                    headers={"Authorization": f"Bearer {self._access_token}"},
                )
                upload_resp.raise_for_status()
                media_id = upload_resp.json().get("id")

            if not media_id:
                await self.send_text(to, f"[Image] {caption}")
                return

            # Step 2: Send message with media ID
            payload = {
                "messaging_product": "whatsapp",
                "to": to,
                "type": "image",
                "image": {"id": media_id, "caption": caption},
            }
            url = f"{GRAPH_API_BASE}/{self._phone_number_id}/messages"
            resp = await self._http.post(url, json=payload)
            resp.raise_for_status()
        except Exception:
            logger.exception("Failed to send WhatsApp image to %s", to)
            await self.send_text(to, f"[Image] {caption}")

    # --- WhatsApp API: download media ---

    async def _download_media(self, media_id: str, extension: str) -> str | None:
        """Download media from WhatsApp: get URL, then download file."""
        try:
            # Step 1: Get the media URL
            url_resp = await self._http.get(f"{GRAPH_API_BASE}/{media_id}")
            url_resp.raise_for_status()
            media_url = url_resp.json().get("url")
            if not media_url:
                return None

            # Step 2: Download the actual file
            file_resp = await self._http.get(media_url)
            file_resp.raise_for_status()

            Path(MEDIA_DIR).mkdir(parents=True, exist_ok=True)
            local_path = os.path.join(MEDIA_DIR, f"wa_{media_id}.{extension}")
            with open(local_path, "wb") as f:
                f.write(file_resp.content)
            return local_path
        except Exception:
            logger.exception("Failed to download WhatsApp media %s", media_id)
            return None

    # --- Proactive messaging (for scheduler) ---

    async def notify(self, phone: str, message: str):
        """Send a proactive notification to a WhatsApp user."""
        await self.send_text(phone, message)

    # --- Utility ---

    @staticmethod
    def _split_message(text: str, max_len: int = 4096) -> list[str]:
        """Split a long message into chunks at newline boundaries."""
        if len(text) <= max_len:
            return [text]
        chunks = []
        while text:
            if len(text) <= max_len:
                chunks.append(text)
                break
            split_at = text.rfind("\n", 0, max_len)
            if split_at == -1:
                split_at = max_len
            chunks.append(text[:split_at])
            text = text[split_at:].lstrip("\n")
        return chunks

    @staticmethod
    def _parse_posting_times(text: str) -> list[str]:
        """Parse posting times from user text (same logic as onboarding.py)."""
        if text.strip().lower() == "default":
            return ["10:00", "14:00", "18:00"]
        parts = [t.strip() for t in text.replace(";", ",").split(",")]
        times = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if "am" in part or "pm" in part:
                is_pm = "pm" in part
                num = part.replace("am", "").replace("pm", "").strip().split(":")[0]
                try:
                    hour = int(num)
                except ValueError:
                    continue
                if is_pm and hour < 12:
                    hour += 12
                if not is_pm and hour == 12:
                    hour = 0
                times.append(f"{hour:02d}:00")
            elif ":" in part:
                times.append(part)
            else:
                try:
                    hour = int(part)
                    times.append(f"{hour:02d}:00")
                except ValueError:
                    pass
        if not times:
            times = ["10:00", "14:00", "18:00"]
        return times
