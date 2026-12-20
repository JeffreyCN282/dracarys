"""User message classification — determines what the user wants."""

import logging
from enum import Enum

from dracarys.brain.engine import LLMEngine
from dracarys.brain.prompts import INTENT_CLASSIFICATION_PROMPT

logger = logging.getLogger(__name__)


class Intent(str, Enum):
    POST = "POST"
    SCHEDULE = "SCHEDULE"
    QUESTION = "QUESTION"
    SETTINGS = "SETTINGS"
    CHAT = "CHAT"
    AUTO = "AUTO"
    IMAGE_GENERATE = "IMAGE_GENERATE"


class IntentClassifier:
    """Classify user messages into action intents."""

    def __init__(self, engine: LLMEngine):
        self.engine = engine

    async def classify(self, message: str) -> Intent:
        """Classify a user message into an intent category."""
        try:
            result = await self.engine.generate(
                system_prompt=INTENT_CLASSIFICATION_PROMPT,
                user_message=message,
            )
            result = result.strip().upper()

            # Try to match to known intents
            for intent in Intent:
                if intent.value in result:
                    return intent

            return Intent.CHAT
        except Exception:
            logger.exception("Intent classification failed, defaulting to CHAT")
            return Intent.CHAT

    def classify_simple(self, message: str) -> Intent:
        """Fast heuristic classification without LLM (fallback)."""
        lower = message.lower().strip()

        # Check for photo/media (handled by caller, not text classification)
        post_signals = [
            "post", "share", "publish", "tweet", "send this",
            "put this", "announce", "promote",
        ]
        schedule_signals = [
            "schedule", "later", "tomorrow", "next week",
            "queue", "plan for",
        ]
        question_signals = [
            "how", "what", "which", "when", "why", "?",
            "analytics", "performance", "stats", "working",
            "engagement", "impressions",
        ]
        settings_signals = [
            "connect", "disconnect", "settings", "preference",
            "change", "update", "timezone", "approval",
        ]
        image_generate_signals = [
            "generate an image", "create an image", "make an image",
            "generate a picture", "create a picture", "make a picture",
            "draw", "design an image", "ai image", "generate art",
            "create a visual", "make a graphic",
        ]
        auto_signals = [
            "handle everything", "auto", "take over",
            "heads down", "you decide", "fire at will",
            "autopilot",
        ]

        for signal in image_generate_signals:
            if signal in lower:
                return Intent.IMAGE_GENERATE

        for signal in auto_signals:
            if signal in lower:
                return Intent.AUTO

        for signal in schedule_signals:
            if signal in lower:
                return Intent.SCHEDULE

        # A question about existing posts can also contain a posting verb.
        if lower.startswith(("how ", "what ", "which ", "when ", "why ")):
            return Intent.QUESTION

        for signal in post_signals:
            if signal in lower:
                return Intent.POST

        for signal in question_signals:
            if signal in lower:
                return Intent.QUESTION

        for signal in settings_signals:
            if signal in lower:
                return Intent.SETTINGS

        # Default: if the message is substantial, treat as content to post
        if len(message) > 30:
            return Intent.POST

        return Intent.CHAT
