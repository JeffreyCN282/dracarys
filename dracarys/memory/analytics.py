"""Performance tracking and insights."""

import json
import logging

from dracarys.memory.store import MemoryStore

logger = logging.getLogger(__name__)


class AnalyticsTracker:
    """Track post performance and generate insights."""

    def __init__(self, store: MemoryStore):
        self.store = store

    async def record_engagement(self, post_id: int, engagement_data: dict):
        """Update a post with engagement metrics."""
        await self.store.update_post_status(
            post_id, status="posted", engagement_data=engagement_data
        )

    async def get_summary(self, limit: int = 20) -> str:
        """Get a text summary of recent post performance."""
        posts = await self.store.get_recent_posts(limit=limit)
        posted = [p for p in posts if p["status"] == "posted"]

        if not posted:
            return "No posted content yet to analyze."

        total = len(posted)
        platforms = {}
        for p in posted:
            platforms.setdefault(p["platform"], 0)
            platforms[p["platform"]] += 1

        lines = [f"Recent activity: {total} posts"]
        for platform, count in platforms.items():
            lines.append(f"  {platform}: {count} posts")

        # Summarize engagement if available
        posts_with_engagement = [
            p for p in posted if p.get("engagement_data")
        ]
        if posts_with_engagement:
            total_likes = 0
            for p in posts_with_engagement:
                data = json.loads(p["engagement_data"]) if isinstance(p["engagement_data"], str) else p["engagement_data"]
                total_likes += data.get("likes", 0)
            lines.append(f"  Total likes across posts: {total_likes}")

        return "\n".join(lines)
