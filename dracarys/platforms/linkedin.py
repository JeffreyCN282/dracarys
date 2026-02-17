"""LinkedIn platform adapter."""

import logging

from dracarys.platforms.base import PlatformAdapter

logger = logging.getLogger(__name__)


class LinkedInAdapter(PlatformAdapter):
    """LinkedIn adapter using OAuth 2.0 and Share API."""

    platform_name = "linkedin"

    def get_constraints(self) -> dict:
        return {
            "max_chars": 3000,
            "max_images": 9,
            "video_max_seconds": 600,
            "max_hashtags": 5,
        }

    async def authenticate(self, credentials: dict) -> bool:
        # TODO: Week 2
        logger.info("LinkedIn authentication not yet implemented")
        return False

    async def post_text(self, text: str) -> dict:
        # TODO: Week 2
        return {"status": "not_implemented"}

    async def post_image(self, text: str, image_path: str) -> dict:
        # TODO: Week 2
        return {"status": "not_implemented"}

    async def post_video(self, text: str, video_path: str) -> dict:
        # TODO: Week 2
        return {"status": "not_implemented"}

    async def get_engagement(self, post_id: str) -> dict:
        return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        return {}
