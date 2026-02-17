"""TikTok platform adapter."""

import logging

from dracarys.platforms.base import PlatformAdapter

logger = logging.getLogger(__name__)


class TikTokAdapter(PlatformAdapter):
    """TikTok adapter using Content Posting API."""

    platform_name = "tiktok"

    def get_constraints(self) -> dict:
        return {
            "max_chars": 300,
            "max_images": 0,
            "video_max_seconds": 600,
            "max_hashtags": 5,
        }

    async def authenticate(self, credentials: dict) -> bool:
        # TODO: Week 2
        logger.info("TikTok authentication not yet implemented")
        return False

    async def post_text(self, text: str) -> dict:
        # TikTok requires video
        return {"status": "error", "message": "TikTok requires video content"}

    async def post_image(self, text: str, image_path: str) -> dict:
        # TODO: Week 2 — photo mode
        return {"status": "not_implemented"}

    async def post_video(self, text: str, video_path: str) -> dict:
        # TODO: Week 2
        return {"status": "not_implemented"}

    async def get_engagement(self, post_id: str) -> dict:
        return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        return {}
