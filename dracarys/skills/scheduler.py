"""Post scheduling and auto-post mode using APScheduler.

Handles:
- One-off scheduled posts (user says "schedule this for tomorrow at 10am")
- Auto-post daily loop (morning content generation, smart scheduling, evening summary)
- DB-backed persistence (scheduled posts survive restarts via re-queuing)
"""

import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

AUTO_POST_JOB_PREFIX = "autopost_"
SUMMARY_JOB_ID = "daily_summary"
WEEKLY_REPORT_JOB_ID = "weekly_report"


class PostScheduler:
    """Schedule posts for future publication and manage auto-post mode."""

    def __init__(self):
        self._scheduler = AsyncIOScheduler(
            jobstores={"default": MemoryJobStore()},
        )
        self._app = None  # Dracarys app reference, set via wire()
        self._bot = None  # Telegram bot instance, set via wire()
        self._chat_id = None  # Primary user chat ID, set via wire()
        self._whatsapp_gateway = None  # WhatsApp gateway instance, set via wire()
        self._whatsapp_phone = None  # Primary WhatsApp user phone, set via wire()

    def wire(self, app, bot=None, chat_id: int | None = None,
             whatsapp_gateway=None, whatsapp_phone: str | None = None):
        """Connect the scheduler to the Dracarys app and messaging gateways."""
        self._app = app
        if bot:
            self._bot = bot
        if chat_id:
            self._chat_id = chat_id
        if whatsapp_gateway:
            self._whatsapp_gateway = whatsapp_gateway
        if whatsapp_phone:
            self._whatsapp_phone = whatsapp_phone

    def start(self):
        """Start the scheduler. Call after wire()."""
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("Post scheduler started")

    def stop(self):
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Post scheduler stopped")

    async def restore_scheduled_posts(self):
        """Re-queue scheduled posts from the database after a restart."""
        if not self._app:
            return
        posts = await self._app.store.get_scheduled_posts()
        now = datetime.utcnow()
        restored = 0
        for post in posts:
            scheduled_for = post.get("scheduled_for")
            if not scheduled_for:
                continue
            try:
                run_date = datetime.fromisoformat(scheduled_for)
            except (ValueError, TypeError):
                continue
            if run_date <= now:
                # Past-due: publish immediately
                run_date = now + timedelta(seconds=10)
            self._scheduler.add_job(
                self._execute_scheduled_post,
                trigger=DateTrigger(run_date=run_date),
                args=[post["id"], post["platform"], post["content"], post.get("media_path")],
                id=f"post_{post['id']}_{post['platform']}",
                replace_existing=True,
            )
            restored += 1
        if restored:
            logger.info("Restored %d scheduled posts from database", restored)

    # --- One-off scheduling ---

    async def schedule_post(
        self,
        platform: str,
        content: str,
        publish_at: datetime,
        media_path: str | None = None,
    ) -> int:
        """Save a scheduled post to DB and queue it in APScheduler. Returns post ID."""
        post_id = await self._app.store.save_post(
            platform=platform,
            content=content,
            media_path=media_path,
            status="scheduled",
            scheduled_for=publish_at.isoformat(),
        )
        self._scheduler.add_job(
            self._execute_scheduled_post,
            trigger=DateTrigger(run_date=publish_at),
            args=[post_id, platform, content, media_path],
            id=f"post_{post_id}_{platform}",
            replace_existing=True,
        )
        logger.info("Scheduled post %d for %s at %s", post_id, platform, publish_at)
        return post_id

    def cancel_post(self, job_id: str):
        """Cancel a scheduled post by job ID."""
        try:
            self._scheduler.remove_job(job_id)
            logger.info("Cancelled scheduled post: %s", job_id)
        except Exception:
            logger.warning("Job %s not found to cancel", job_id)

    def get_pending_jobs(self) -> list[dict]:
        """Get all pending scheduled posts."""
        return [
            {
                "id": job.id,
                "next_run": str(job.next_run_time),
                "args": job.args,
            }
            for job in self._scheduler.get_jobs()
            if not job.id.startswith(AUTO_POST_JOB_PREFIX) and job.id not in (SUMMARY_JOB_ID, WEEKLY_REPORT_JOB_ID)
        ]

    # --- Auto-post mode ---

    async def enable_auto_post(self, timezone: str = "America/Chicago"):
        """Enable auto-post mode: daily content generation + evening summary."""
        prefs = self._app.config.get("preferences", {})
        posting_times = prefs.get("posting_times", ["10:00", "14:00", "18:00"])
        tz = timezone

        # Morning content generation job — runs 1 hour before first posting time
        first_hour, first_min = map(int, posting_times[0].split(":"))
        gen_hour = max(0, first_hour - 1)
        self._scheduler.add_job(
            self._auto_generate_content,
            trigger=CronTrigger(hour=gen_hour, minute=first_min, timezone=tz),
            id=f"{AUTO_POST_JOB_PREFIX}generate",
            replace_existing=True,
        )

        # Evening summary — 9 PM daily
        self._scheduler.add_job(
            self._send_daily_summary,
            trigger=CronTrigger(hour=21, minute=0, timezone=tz),
            id=SUMMARY_JOB_ID,
            replace_existing=True,
        )

        # Weekly report — Sunday at 10 AM
        self._scheduler.add_job(
            self._send_weekly_report,
            trigger=CronTrigger(day_of_week="sun", hour=10, minute=0, timezone=tz),
            id=WEEKLY_REPORT_JOB_ID,
            replace_existing=True,
        )

        await self._app.store.set_preference("auto_post_enabled", "true")
        logger.info("Auto-post mode enabled (timezone=%s, posting_times=%s)", tz, posting_times)

    async def disable_auto_post(self):
        """Disable auto-post mode and remove cron jobs."""
        for job in self._scheduler.get_jobs():
            if job.id.startswith(AUTO_POST_JOB_PREFIX) or job.id in (SUMMARY_JOB_ID, WEEKLY_REPORT_JOB_ID):
                self._scheduler.remove_job(job.id)
        await self._app.store.set_preference("auto_post_enabled", "false")
        logger.info("Auto-post mode disabled")

    async def is_auto_post_enabled(self) -> bool:
        val = await self._app.store.get_preference("auto_post_enabled")
        return val == "true"

    # --- Internal: auto-post content generation ---

    async def _auto_generate_content(self):
        """Daily auto-post: pick unused media or generate topic, create posts, schedule them."""
        logger.info("Auto-post: generating daily content")
        try:
            brand = await self._app.brand_manager.get_profile()
            if not brand:
                logger.warning("Auto-post: no brand profile, skipping")
                return

            # Check for unused media
            unused_media = await self._app.store.get_unused_media(limit=1)
            media_path = unused_media[0]["file_path"] if unused_media else None
            images = [media_path] if media_path else None

            # Build prompt for auto-content
            if media_path:
                user_input = (
                    "Create engaging posts for today using this photo. "
                    "Make it relevant and timely."
                )
            else:
                user_input = (
                    "Create engaging posts for today. Think about what would resonate "
                    "with the audience right now. Be creative and on-brand."
                )

            context = {
                "input": user_input,
                "brand": brand,
                "images": images,
                "history": await self._app.store.get_recent_posts(limit=5),
            }

            result = await self._app.content_writer.execute(context)
            if result["status"] != "success":
                logger.error("Auto-post: content generation failed: %s", result["message"])
                return

            drafts = result["result"]
            if "raw" in drafts and len(drafts) == 1:
                logger.warning("Auto-post: could not parse platform-specific drafts")
                return

            # Schedule posts at configured posting times
            prefs = self._app.config.get("preferences", {})
            posting_times = prefs.get("posting_times", ["10:00", "14:00", "18:00"])
            connected = await self._app.get_connected_platforms()
            platforms = [p for p in drafts if p != "raw" and p in connected]

            if not platforms:
                # No connected platforms — save as drafts anyway
                for platform, content in drafts.items():
                    if platform == "raw":
                        continue
                    await self._app.store.save_post(
                        platform=platform, content=content,
                        media_path=media_path, status="draft",
                    )
                logger.info("Auto-post: saved %d drafts (no connected platforms)", len(drafts))
                return

            now = datetime.utcnow()
            today = now.date()
            scheduled_count = 0
            for i, platform in enumerate(platforms):
                time_idx = i % len(posting_times)
                hour, minute = map(int, posting_times[time_idx].split(":"))
                publish_at = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
                # If the time has already passed today, schedule for tomorrow
                if publish_at <= now:
                    publish_at += timedelta(days=1)
                await self.schedule_post(
                    platform=platform,
                    content=drafts[platform],
                    publish_at=publish_at,
                    media_path=media_path,
                )
                scheduled_count += 1

            logger.info("Auto-post: scheduled %d posts", scheduled_count)

            # Notify user via Telegram
            await self._notify(
                f"Auto-post: I've prepared {scheduled_count} posts for today and "
                f"scheduled them at your preferred times. Fire at will."
            )

        except Exception:
            logger.exception("Auto-post daily content generation failed")

    # --- Internal: execute a scheduled post ---

    async def _execute_scheduled_post(
        self, post_id: int, platform: str, content: str, media_path: str | None
    ):
        """Fired by APScheduler when a scheduled post is due."""
        logger.info("Executing scheduled post %d for %s", post_id, platform)
        if not self._app:
            logger.error("No app wired — cannot publish")
            return

        try:
            result = await self._app.publish_single(platform, content, media_path)
            status = result.get("status", "failed")
            await self._app.store.update_post_status(post_id, status)

            if status == "posted":
                await self._notify(f"Scheduled post published to {platform}.")
            else:
                await self._notify(
                    f"Scheduled post for {platform} failed: {result.get('message', 'unknown error')}"
                )
        except Exception:
            logger.exception("Scheduled post %d failed for %s", post_id, platform)
            await self._app.store.update_post_status(post_id, "failed")
            await self._notify(f"Scheduled post for {platform} failed with an error.")

    # --- Internal: daily summary ---

    async def _send_daily_summary(self):
        """Send a daily summary of today's posts and engagement to the user."""
        logger.info("Generating daily summary")
        try:
            # Poll fresh engagement data before summarizing
            await self._app.analytics.poll_engagement()

            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            posts = await self._app.store.get_posts_since(today_start.isoformat())

            if not posts:
                await self._notify("Daily summary: No posts today. Send me something to work with tomorrow!")
                return

            posted = [p for p in posts if p["status"] == "posted"]
            scheduled = [p for p in posts if p["status"] == "scheduled"]
            failed = [p for p in posts if p["status"] == "failed"]

            lines = ["Daily summary:\n"]
            if posted:
                platforms = set(p["platform"] for p in posted)
                lines.append(f"  Posted: {len(posted)} posts to {', '.join(platforms)}")
            if scheduled:
                lines.append(f"  Still scheduled: {len(scheduled)} posts pending")
            if failed:
                lines.append(f"  Failed: {len(failed)} posts")

            if not posted and not scheduled:
                lines.append("  No activity today.")

            await self._notify("\n".join(lines))
        except Exception:
            logger.exception("Daily summary generation failed")

    # --- Internal: weekly report ---

    async def _send_weekly_report(self):
        """Send a weekly performance recap via Telegram (runs Sunday 10 AM)."""
        logger.info("Generating weekly report")
        try:
            await self._app.analytics.poll_engagement()

            week_start = datetime.utcnow() - timedelta(days=7)
            posts = await self._app.store.get_posts_since(week_start.isoformat())

            if not posts:
                await self._notify("Weekly recap: No posts this week. Let's change that next week!")
                return

            posted = [p for p in posts if p["status"] == "posted"]
            failed = [p for p in posts if p["status"] == "failed"]
            drafts = [p for p in posts if p["status"] == "draft"]

            # Per-platform breakdown
            platform_counts = {}
            for p in posted:
                platform_counts[p["platform"]] = platform_counts.get(p["platform"], 0) + 1

            lines = ["Weekly recap (last 7 days):\n"]
            lines.append(f"  Total posted: {len(posted)}")
            if platform_counts:
                breakdown = ", ".join(f"{p}: {c}" for p, c in platform_counts.items())
                lines.append(f"  By platform: {breakdown}")
            if drafts:
                lines.append(f"  Drafts (not posted): {len(drafts)}")
            if failed:
                lines.append(f"  Failed: {len(failed)}")

            # Try to get an LLM-powered insight
            try:
                report = await self._app.analytics_reporter.execute({
                    "question": "Give me a concise weekly performance summary with one actionable recommendation.",
                    "days": 7,
                    "poll_first": False,
                })
                if report["status"] == "success":
                    lines.append(f"\nInsight: {report['result']}")
            except Exception:
                pass

            await self._notify("\n".join(lines))
        except Exception:
            logger.exception("Weekly report generation failed")

    # --- Telegram notification helper ---

    async def _notify(self, message: str):
        """Send a proactive message to the user via Telegram and/or WhatsApp."""
        sent = False

        if self._bot and self._chat_id:
            try:
                await self._bot.send_message(self._chat_id, message)
                sent = True
            except Exception:
                logger.exception("Failed to send Telegram notification")

        if self._whatsapp_gateway and self._whatsapp_phone:
            try:
                await self._whatsapp_gateway.notify(self._whatsapp_phone, message)
                sent = True
            except Exception:
                logger.exception("Failed to send WhatsApp notification")

        if not sent:
            logger.warning("Cannot notify: no messaging gateway configured")
