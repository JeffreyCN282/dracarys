"""Brand voice learning and enforcement."""

import logging

from dracarys.brain.engine import LLMEngine
from dracarys.memory.brand import BrandManager

logger = logging.getLogger(__name__)

VOICE_ANALYSIS_PROMPT = """Analyze the following example posts and extract the brand voice attributes.

Return a JSON object with:
- "tone": one or two words describing the overall tone (e.g., "casual and proud")
- "keywords": list of 5-10 recurring themes or words
- "style": brief description of writing style
- "do": list of things this voice does (e.g., "uses slang", "includes emojis")
- "dont": list of things this voice avoids (e.g., "never uses corporate jargon")

Example posts:
{examples}

Respond with ONLY the JSON object, no other text."""


class VoiceManager:
    """Learn and maintain brand voice from example content."""

    def __init__(self, engine: LLMEngine, brand_manager: BrandManager):
        self.engine = engine
        self.brand_manager = brand_manager

    async def learn_from_examples(self, examples: list[str]) -> dict:
        """Analyze example posts to extract voice attributes."""
        examples_text = "\n---\n".join(examples)

        try:
            result = await self.engine.generate(
                system_prompt=VOICE_ANALYSIS_PROMPT.format(examples=examples_text),
                user_message="Analyze these posts and extract the brand voice.",
            )
            # Parse the JSON response
            import json
            # Strip markdown code fences if present
            cleaned = result.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]
            voice_attrs = json.loads(cleaned)

            await self.brand_manager.update_voice(voice_attrs)
            logger.info("Voice learned from %d examples", len(examples))
            return voice_attrs
        except Exception:
            logger.exception("Failed to analyze voice from examples")
            # Return sensible defaults
            default = {
                "tone": "friendly and professional",
                "keywords": [],
                "style": "conversational",
                "do": ["be authentic"],
                "dont": ["sound robotic"],
            }
            await self.brand_manager.update_voice(default)
            return default
