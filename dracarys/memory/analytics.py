"""Performance tracking, engagement polling, and insights."""

import json
import logging
from datetime import datetime, timedelta

from dracarys.memory.store import MemoryStore

logger = logging.getLogger(__name__)


class AnalyticsTracker:
    """Track post performance and generate insights."""

    def __init__(self, store: MemoryStore):
        self.store = store
        self._platform_adapters = {}  # Set via wire()

    def wire(self, platform_adapters: dict):
        """Connect platform adapters for engagement fetching."""
        self._platform_adapters = platform_adapters

    async def poll_engagement(self):
        """Fetch fresh engagement data from platform APIs for recent posts.

        Polls posts that were published in the last 7 days and updates their
        engagement_data in the database.
        """
        since = (datetime.utcnow() - timedelta(days=7)).isoformat()
        posts = await self.store.get_posts_since(since)
        posted = [p for p in posts if p["status"] == "posted"]

        if not posted:
            return 0

        updated = 0
        for post in posted:
            platform = post["platform"]
            adapter = self._platform_adapters.get(platform)
            if not adapter:
                continue

            # We need a platform post ID to fetch engagement.
            # Check if we have one stored in engagement_data already.
            existing = {}
            if post.get("engagement_data"):
                try:
                    existing = json.loads(post["engagement_data"]) if isinstance(
                        post["engagement_data"], str
                    ) else post["engagement_data"]
                except (json.JSONDecodeError, TypeError):
                    existing = {}

            post_ext_id = existing.get("platform_post_id")
            if not post_ext_id:
                # No external post ID — can't poll. Skip.
                continue

            try:
                engagement = await adapter.get_engagement(post_ext_id)
                if engagement:
                    engagement["platform_post_id"] = post_ext_id
                    engagement["polled_at"] = datetime.utcnow().isoformat()
                    await self.record_engagement(post["id"], engagement)
                    updated += 1
            except Exception:
                logger.exception("Failed to poll engagement for post %d on %s", post["id"], platform)

        logger.info("Polled engagement for %d/%d posts", updated, len(posted))
        return updated

    async def record_engagement(self, post_id: int, engagement_data: dict):
        """Update a post with engagement metrics."""
        await self.store.update_post_status(
            post_id, status="posted", engagement_data=engagement_data
        )

    async def get_summary(self, limit: int = 50) -> str:
        """Get a text summary of recent post performance."""
        posts = await self.store.get_recent_posts(limit=limit)
        posted = [p for p in posts if p["status"] == "posted"]

        if not posted:
            return "No posted content yet to analyze."

        total = len(posted)
        platforms = {}
        for p in posted:
            platforms.setdefault(p["platform"], []).append(p)

        lines = [f"Recent activity: {total} posts\n"]

        # Per-platform breakdown
        for platform, platform_posts in platforms.items():
            lines.append(f"  {platform}: {len(platform_posts)} posts")

            # Aggregate engagement
            total_likes = 0
            total_comments = 0
            total_impressions = 0
            total_shares = 0
            total_views = 0
            total_saves = 0
            engaged_count = 0

            for p in platform_posts:
                if not p.get("engagement_data"):
                    continue
                try:
                    data = json.loads(p["engagement_data"]) if isinstance(
                        p["engagement_data"], str
                    ) else p["engagement_data"]
                except (json.JSONDecodeError, TypeError):
                    continue
                engaged_count += 1
                total_likes += data.get("likes", 0)
                total_comments += data.get("comments", 0)
                total_impressions += data.get("impressions", 0)
                total_shares += data.get("shares", data.get("retweets", 0))
                total_views += data.get("views", 0)
                total_saves += data.get("saves", 0)

            if engaged_count > 0:
                metrics = []
                if total_likes:
                    metrics.append(f"{total_likes} likes")
                if total_comments:
                    metrics.append(f"{total_comments} comments")
                if total_impressions:
                    metrics.append(f"{total_impressions} impressions")
                if total_shares:
                    metrics.append(f"{total_shares} shares")
                if total_views:
                    metrics.append(f"{total_views} views")
                if total_saves:
                    metrics.append(f"{total_saves} saves")
                if metrics:
                    lines.append(f"    Engagement: {', '.join(metrics)}")

        # Find top post
        top_post = self._find_top_post(posted)
        if top_post:
            lines.append(f"\nTop performer: {top_post['platform']} post")
            preview = top_post["content"][:80] + "..." if len(top_post["content"]) > 80 else top_post["content"]
            lines.append(f"  \"{preview}\"")
            if top_post.get("engagement_data"):
                try:
                    data = json.loads(top_post["engagement_data"]) if isinstance(
                        top_post["engagement_data"], str
                    ) else top_post["engagement_data"]
                    likes = data.get("likes", 0)
                    lines.append(f"  {likes} likes")
                except (json.JSONDecodeError, TypeError):
                    pass

        return "\n".join(lines)

    async def get_detailed_analytics(self, days: int = 7) -> str:
        """Get a detailed analytics report for the given period."""
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        posts = await self.store.get_posts_since(since)

        if not posts:
            return f"No posts in the last {days} days."

        posted = [p for p in posts if p["status"] == "posted"]
        scheduled = [p for p in posts if p["status"] == "scheduled"]
        failed = [p for p in posts if p["status"] == "failed"]
        drafts = [p for p in posts if p["status"] == "draft"]

        lines = [f"Analytics for the last {days} days:\n"]
        lines.append(f"Total posts: {len(posts)}")
        lines.append(f"  Published: {len(posted)}")
        if scheduled:
            lines.append(f"  Scheduled: {len(scheduled)}")
        if drafts:
            lines.append(f"  Drafts: {len(drafts)}")
        if failed:
            lines.append(f"  Failed: {len(failed)}")

        if posted:
            # Platform breakdown
            platforms = {}
            for p in posted:
                platforms.setdefault(p["platform"], []).append(p)

            lines.append("\nBy platform:")
            for platform, platform_posts in platforms.items():
                lines.append(f"\n  {platform} ({len(platform_posts)} posts):")
                agg = self._aggregate_engagement(platform_posts)
                for metric, value in agg.items():
                    if value > 0:
                        lines.append(f"    {metric}: {value}")

            # Best performing content type
            top = self._find_top_post(posted)
            if top:
                lines.append(f"\nBest performer:")
                preview = top["content"][:100] + "..." if len(top["content"]) > 100 else top["content"]
                lines.append(f"  [{top['platform']}] \"{preview}\"")

            # Posting frequency
            if len(posted) >= 2:
                dates = set()
                for p in posted:
                    if p.get("posted_at"):
                        try:
                            dates.add(datetime.fromisoformat(p["posted_at"]).date())
                        except (ValueError, TypeError):
                            pass
                if dates:
                    lines.append(f"\nActive days: {len(dates)} out of {days}")

        return "\n".join(lines)

    def _aggregate_engagement(self, posts: list[dict]) -> dict:
        """Aggregate engagement metrics across a list of posts."""
        totals = {
            "likes": 0, "comments": 0, "impressions": 0,
            "shares": 0, "views": 0, "saves": 0,
        }
        for p in posts:
            if not p.get("engagement_data"):
                continue
            try:
                data = json.loads(p["engagement_data"]) if isinstance(
                    p["engagement_data"], str
                ) else p["engagement_data"]
            except (json.JSONDecodeError, TypeError):
                continue
            totals["likes"] += data.get("likes", 0)
            totals["comments"] += data.get("comments", 0)
            totals["impressions"] += data.get("impressions", 0)
            totals["shares"] += data.get("shares", data.get("retweets", 0))
            totals["views"] += data.get("views", 0)
            totals["saves"] += data.get("saves", 0)
        return totals

    def _find_top_post(self, posts: list[dict]) -> dict | None:
        """Find the post with the highest engagement (by likes)."""
        best = None
        best_likes = -1
        for p in posts:
            if not p.get("engagement_data"):
                continue
            try:
                data = json.loads(p["engagement_data"]) if isinstance(
                    p["engagement_data"], str
                ) else p["engagement_data"]
                likes = data.get("likes", 0)
                if likes > best_likes:
                    best_likes = likes
                    best = p
            except (json.JSONDecodeError, TypeError):
                continue
        return best
