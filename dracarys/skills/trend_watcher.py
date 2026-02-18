"""Trend watcher skill — suggests timely content ideas based on brand and recent activity."""

import json
import logging
from datetime import datetime

from dracarys.brain.engine import LLMEngine
from dracarys.memory.store import MemoryStore
from dracarys.skills.base import Skill

logger = logging.getLogger(__name__)

TREND_PROMPT = """You are a social media strategist. Based on the brand profile and recent post history below, suggest timely content ideas.

Consider:
- Current day of the week and time of year (today is {today})
- What the brand has posted recently (avoid repetition)
- General social media trends and seasonal topics
- Content gaps — what types of posts are missing from the history

Brand: {brand_name}
Description: {brand_description}

Recent posts (last 7 days):
{recent_posts}

Return a JSON object with:
{{
  "ideas": [
    {{
      "topic": "Brief topic description",
      "angle": "How to approach it for this brand",
      "platforms": ["best platform(s) for this idea"],
      "urgency": "now | this_week | anytime"
    }}
  ],
  "content_gaps": ["Types of content the brand hasn't posted recently"],
  "seasonal_hooks": ["Any relevant upcoming dates, events, or trends"]
}}

Suggest 3-5 ideas. Respond with ONLY the JSON object."""


class TrendWatcher(Skill):
    """Suggest timely content ideas based on brand, history, and trends."""

    name = "trend_watcher"
    description = "Suggest timely content ideas and identify content gaps"
    version = "0.1.0"

    def __init__(self, engine: LLMEngine, store: MemoryStore):
        self.engine = engine
        self.store = store

    async def execute(self, context: dict) -> dict:
        """Generate trend-based content suggestions.

        Context:
            brand: Brand profile dict
            days: Number of days of history to consider (default 7)
        """
        brand = context.get("brand", {})
        days = context.get("days", 7)

        # Fetch recent posts
        from datetime import timedelta
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        recent = await self.store.get_posts_since(since)

        recent_text = "None — no posts in this period." if not recent else "\n".join(
            f"- [{p['platform']}] {p['content'][:100]}..." if len(p['content']) > 100
            else f"- [{p['platform']}] {p['content']}"
            for p in recent[:15]
        )

        try:
            result = await self.engine.generate(
                system_prompt=TREND_PROMPT.format(
                    today=datetime.utcnow().strftime("%A, %B %d, %Y"),
                    brand_name=brand.get("name", "the brand"),
                    brand_description=brand.get("description", ""),
                    recent_posts=recent_text,
                ),
                user_message="What should this brand post about next? Give me ideas.",
            )

            cleaned = result.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]
            data = json.loads(cleaned)

            return {
                "result": data,
                "status": "success",
                "message": f"Generated {len(data.get('ideas', []))} content ideas",
            }
        except Exception as e:
            logger.exception("Trend watching failed")
            return {"result": None, "status": "error", "message": str(e)}

    async def get_summary(self, brand: dict | None = None) -> str:
        """Human-readable trend summary for Telegram display."""
        result = await self.execute({"brand": brand or {}, "days": 7})

        if result["status"] != "success" or not result["result"]:
            return "Couldn't generate trend suggestions right now. Try again later."

        data = result["result"]
        lines = ["Content ideas for this week:\n"]

        for i, idea in enumerate(data.get("ideas", []), 1):
            urgency = idea.get("urgency", "anytime")
            urgency_tag = {"now": "[NOW]", "this_week": "[THIS WEEK]"}.get(urgency, "")
            platforms = ", ".join(idea.get("platforms", []))
            lines.append(f"{i}. {urgency_tag} {idea['topic']}")
            lines.append(f"   Angle: {idea.get('angle', '')}")
            if platforms:
                lines.append(f"   Best for: {platforms}")
            lines.append("")

        gaps = data.get("content_gaps", [])
        if gaps:
            lines.append(f"Content gaps: {', '.join(gaps)}")

        hooks = data.get("seasonal_hooks", [])
        if hooks:
            lines.append(f"Seasonal hooks: {', '.join(hooks)}")

        return "\n".join(lines)
