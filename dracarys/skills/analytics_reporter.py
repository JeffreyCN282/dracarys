"""Analytics reporter skill — summarizes performance data via LLM."""

import logging

from dracarys.brain.engine import LLMEngine
from dracarys.memory.analytics import AnalyticsTracker
from dracarys.skills.base import Skill

logger = logging.getLogger(__name__)

ANALYTICS_PROMPT = """You are Dracarys, a social media dragon analyzing performance data.

Given the analytics data below, provide a concise, actionable summary for the user.
Be direct and specific. Highlight what's working, what isn't, and what to do next.

Keep it conversational — you're a trusted teammate, not a corporate dashboard.
Use plain language. No jargon. Be brief (under 200 words).

Analytics data:
{analytics_data}

User's question (if any): {question}"""


class AnalyticsReporter(Skill):
    """Generate human-readable analytics summaries."""

    name = "analytics_reporter"
    description = "Summarize social media performance and provide recommendations"
    version = "0.1.0"

    def __init__(self, engine: LLMEngine, analytics: AnalyticsTracker):
        self.engine = engine
        self.analytics = analytics

    async def execute(self, context: dict) -> dict:
        """Generate an analytics report.

        context keys:
            question (str): Optional user question about performance
            days (int): Number of days to analyze (default 7)
            poll_first (bool): Whether to poll fresh engagement before reporting
        """
        question = context.get("question", "")
        days = context.get("days", 7)
        poll_first = context.get("poll_first", True)

        try:
            # Optionally poll fresh engagement data
            if poll_first:
                updated = await self.analytics.poll_engagement()
                if updated:
                    logger.info("Polled engagement for %d posts before report", updated)

            # Get detailed analytics
            analytics_data = await self.analytics.get_detailed_analytics(days=days)

            # Generate human-readable summary via LLM
            prompt = ANALYTICS_PROMPT.format(
                analytics_data=analytics_data,
                question=question or "Give me an overview of how things are going.",
            )

            response = await self.engine.generate(
                system_prompt=prompt,
                user_message=question or "How are my social media posts performing?",
            )

            return {
                "result": response.strip(),
                "raw_data": analytics_data,
                "status": "success",
                "message": "Analytics report generated",
            }
        except Exception as e:
            logger.exception("Analytics report generation failed")
            return {"result": None, "status": "error", "message": str(e)}
