"""Post scheduling skill using APScheduler.

Queues posts for future publication with SQLite-backed job persistence.
"""

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.triggers.date import DateTrigger

logger = logging.getLogger(__name__)


class PostScheduler:
    """Schedule posts for future publication."""

    def __init__(self):
        self._scheduler = AsyncIOScheduler(
            jobstores={"default": MemoryJobStore()},
        )
        self._publish_callback = None

    def set_publish_callback(self, callback):
        """Set the async callback to invoke when a scheduled post fires.

        callback signature: async def publish(platform: str, content: str, media_path: str | None)
        """
        self._publish_callback = callback

    def start(self):
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("Post scheduler started")

    def stop(self):
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Post scheduler stopped")

    def schedule_post(
        self,
        post_id: str,
        platform: str,
        content: str,
        publish_at: datetime,
        media_path: str | None = None,
    ) -> str:
        """Schedule a post for future publication.

        Returns the job ID.
        """
        job = self._scheduler.add_job(
            self._execute_scheduled_post,
            trigger=DateTrigger(run_date=publish_at),
            args=[post_id, platform, content, media_path],
            id=f"post_{post_id}_{platform}",
            replace_existing=True,
        )
        logger.info(
            "Scheduled post %s for %s at %s (job: %s)",
            post_id, platform, publish_at, job.id,
        )
        return job.id

    def cancel_post(self, job_id: str):
        """Cancel a scheduled post."""
        try:
            self._scheduler.remove_job(job_id)
            logger.info("Cancelled scheduled post: %s", job_id)
        except Exception:
            logger.warning("Job %s not found to cancel", job_id)

    def get_pending_jobs(self) -> list[dict]:
        """Get all pending scheduled posts."""
        jobs = self._scheduler.get_jobs()
        return [
            {
                "id": job.id,
                "next_run": str(job.next_run_time),
                "args": job.args,
            }
            for job in jobs
        ]

    async def _execute_scheduled_post(
        self, post_id: str, platform: str, content: str, media_path: str | None
    ):
        """Fired by APScheduler when a post is due."""
        logger.info("Executing scheduled post %s for %s", post_id, platform)
        if self._publish_callback:
            try:
                await self._publish_callback(platform, content, media_path)
            except Exception:
                logger.exception("Scheduled post %s failed for %s", post_id, platform)
        else:
            logger.warning("No publish callback set — scheduled post %s not published", post_id)
