"""Hashtag researcher skill — suggests platform-appropriate hashtags for posts."""

import json
import logging

from dracarys.brain.engine import LLMEngine
from dracarys.skills.base import Skill

logger = logging.getLogger(__name__)

HASHTAG_PROMPT = """You are a social media hashtag expert. Given the post content and target platform, suggest relevant hashtags.

Platform rules:
- X (Twitter): 2 hashtags max. Short, punchy, trending if possible.
- Instagram: Up to 15 hashtags. Mix of popular and niche. Put in a block.
- LinkedIn: 3-5 hashtags. Professional, industry-relevant.
- TikTok: 3-5 hashtags. Trend-aware, discoverable, include at least one broad hashtag.

Return ONLY a JSON object with this format:
{{
  "hashtags": ["#hashtag1", "#hashtag2", ...],
  "reasoning": "Brief explanation of why these hashtags were chosen"
}}

No other text."""

# Platform hashtag limits
PLATFORM_LIMITS = {
    "x": 2,
    "instagram": 15,
    "linkedin": 5,
    "tiktok": 5,
}


class HashtagResearcher(Skill):
    """Suggest relevant hashtags for a post based on platform and content."""

    name = "hashtag_researcher"
    description = "Suggest platform-appropriate hashtags for social media posts"
    version = "0.1.0"

    def __init__(self, engine: LLMEngine):
        self.engine = engine

    async def execute(self, context: dict) -> dict:
        """Research and suggest hashtags.

        Context:
            input: The post content to generate hashtags for
            platform: Target platform (x, instagram, linkedin, tiktok)
            brand: Brand profile dict (optional, for relevance)
        """
        content = context.get("input", "")
        platform = context.get("platform", "instagram")
        brand = context.get("brand", {})
        limit = PLATFORM_LIMITS.get(platform, 5)

        brand_context = ""
        if brand:
            brand_context = f"\nBrand: {brand.get('name', '')} — {brand.get('description', '')}"

        try:
            result = await self.engine.generate(
                system_prompt=HASHTAG_PROMPT,
                user_message=(
                    f"Platform: {platform} (max {limit} hashtags)\n"
                    f"Post content: {content}"
                    f"{brand_context}"
                ),
            )

            # Parse JSON response
            cleaned = result.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]
            data = json.loads(cleaned)

            hashtags = data.get("hashtags", [])[:limit]
            reasoning = data.get("reasoning", "")

            return {
                "result": hashtags,
                "status": "success",
                "message": reasoning,
                "platform": platform,
            }
        except Exception as e:
            logger.exception("Hashtag research failed for %s", platform)
            return {"result": [], "status": "error", "message": str(e)}

    async def suggest_for_all_platforms(self, content: str, brand: dict | None = None) -> dict:
        """Generate hashtags for all platforms at once. Returns {platform: [hashtags]}."""
        results = {}
        for platform in PLATFORM_LIMITS:
            result = await self.execute({
                "input": content,
                "platform": platform,
                "brand": brand or {},
            })
            if result["status"] == "success":
                results[platform] = result["result"]
            else:
                results[platform] = []
        return results
