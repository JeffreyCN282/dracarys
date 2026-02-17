"""X (Twitter) platform adapter."""

import logging

from dracarys.platforms.base import PlatformAdapter

logger = logging.getLogger(__name__)


class XTwitterAdapter(PlatformAdapter):
    """X (Twitter) adapter using OAuth 2.0 with PKCE and X API v2."""

    platform_name = "x"

    def get_constraints(self) -> dict:
        return {
            "max_chars": 280,
            "max_images": 4,
            "video_max_seconds": 140,
            "max_hashtags": 2,
        }

    async def authenticate(self, credentials: dict) -> bool:
        # TODO: Week 2 — OAuth 2.0 PKCE flow via tweepy
        logger.info("X authentication not yet implemented")
        return False

    async def post_text(self, text: str) -> dict:
        # TODO: Week 2
        logger.info("X posting not yet implemented")
        return {"status": "not_implemented"}

    async def post_image(self, text: str, image_path: str) -> dict:
        # TODO: Week 2
        return {"status": "not_implemented"}

    async def post_video(self, text: str, video_path: str) -> dict:
        # TODO: Week 2
        return {"status": "not_implemented"}

    async def get_engagement(self, post_id: str) -> dict:
        # TODO: Week 2
        return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        # TODO: Week 3
        return {}
