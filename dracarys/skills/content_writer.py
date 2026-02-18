"""Core content generation skill — transforms user input into platform-optimized content."""

import logging
import re

from dracarys.brain.engine import LLMEngine
from dracarys.brain.prompts import CONTENT_WRITER_PROMPT, MULTI_PLATFORM_PROMPT
from dracarys.skills.base import Skill

logger = logging.getLogger(__name__)

# Platform constraints
PLATFORM_CONSTRAINTS = {
    "x": {"max_chars": 280, "max_images": 4, "max_hashtags": 2},
    "linkedin": {"max_chars": 3000, "max_images": 9, "max_hashtags": 5},
    "instagram": {"max_chars": 2200, "max_images": 10, "max_hashtags": 15},
    "tiktok": {"max_chars": 300, "max_images": 0, "max_hashtags": 5},
}


class ContentWriter(Skill):
    """Generate platform-specific social media content from user input."""

    name = "content_writer"
    description = "Generate platform-specific text from user input"
    version = "0.1.0"

    def __init__(self, engine: LLMEngine):
        self.engine = engine

    async def execute(self, context: dict) -> dict:
        """Generate content for all platforms at once."""
        brand = context.get("brand", {})
        user_input = context.get("input", "")
        history = context.get("history", [])
        example_posts = context.get("example_posts", "None yet — this is the first post.")
        voice_context = context.get("voice_context", "")

        brand_name = brand.get("name", "the brand")
        brand_description = brand.get("description", "")

        # Use the rich voice context if provided, otherwise build from attrs
        if voice_context:
            voice_str = voice_context
        else:
            voice_attrs = brand.get("voice_attributes", {})
            if voice_attrs and isinstance(voice_attrs, dict):
                voice_str = ", ".join(f"{k}: {v}" for k, v in voice_attrs.items())
            else:
                voice_str = str(voice_attrs) if voice_attrs else "friendly and professional"

        prompt = MULTI_PLATFORM_PROMPT.format(
            brand_name=brand_name,
            brand_description=brand_description,
            voice_attributes=voice_str or "friendly and professional",
            example_posts=example_posts,
        )

        try:
            result = await self.engine.generate(
                system_prompt=prompt,
                user_message=user_input,
                images=context.get("images"),
            )

            drafts = self._parse_multi_platform(result)
            return {"result": drafts, "status": "success", "message": "Drafts generated"}
        except Exception as e:
            logger.exception("Content generation failed")
            return {"result": None, "status": "error", "message": str(e)}

    async def generate_for_platform(self, context: dict, platform: str) -> dict:
        """Generate content for a single platform."""
        brand = context.get("brand", {})
        user_input = context.get("input", "")
        constraints = PLATFORM_CONSTRAINTS.get(platform, {})
        example_posts = context.get("example_posts", "None yet.")

        prompt = CONTENT_WRITER_PROMPT.format(
            brand_name=brand.get("name", "the brand"),
            brand_description=brand.get("description", ""),
            voice_attributes=brand.get("voice_attributes", "friendly and professional"),
            platform=platform,
            constraints=constraints,
            example_posts=example_posts,
        )

        try:
            result = await self.engine.generate(
                system_prompt=prompt,
                user_message=user_input,
                images=context.get("images"),
            )
            return {"result": result.strip(), "status": "success", "message": f"{platform} draft ready"}
        except Exception as e:
            logger.exception("Content generation failed for %s", platform)
            return {"result": None, "status": "error", "message": str(e)}

    def _parse_multi_platform(self, raw: str) -> dict:
        """Parse the multi-platform LLM response into per-platform drafts."""
        drafts = {}
        # Match sections like "INSTAGRAM:", "X:", "LINKEDIN:", "TIKTOK:"
        sections = re.split(
            r'\n(?=(?:INSTAGRAM|X|LINKEDIN|TIKTOK|Instagram|Twitter|Linkedin|TikTok):)',
            raw,
            flags=re.IGNORECASE,
        )

        platform_map = {
            "instagram": "instagram",
            "x": "x",
            "twitter": "x",
            "linkedin": "linkedin",
            "tiktok": "tiktok",
        }

        for section in sections:
            section = section.strip()
            if not section:
                continue
            # Extract platform label
            match = re.match(r'^(INSTAGRAM|X|TWITTER|LINKEDIN|TIKTOK)\s*:\s*', section, re.IGNORECASE)
            if match:
                label = match.group(1).lower()
                platform = platform_map.get(label)
                if platform:
                    content = section[match.end():].strip()
                    drafts[platform] = content

        # If parsing failed, return the raw text under a generic key
        if not drafts:
            drafts["raw"] = raw

        return drafts
