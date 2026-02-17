"""Instagram platform adapter."""

import logging

from dracarys.platforms.base import PlatformAdapter

logger = logging.getLogger(__name__)


class InstagramAdapter(PlatformAdapter):
    """Instagram adapter using Graph API via Facebook/Meta OAuth."""

    platform_name = "instagram"

    def get_constraints(self) -> dict:
        return {
            "max_chars": 2200,
            "max_images": 10,
            "video_max_seconds": 90,
            "max_hashtags": 15,
        }

    async def authenticate(self, credentials: dict) -> bool:
        # TODO: Week 2
        logger.info("Instagram authentication not yet implemented")
        return False

    async def post_text(self, text: str) -> dict:
        # Instagram requires media — text-only not supported
        return {"status": "error", "message": "Instagram requires an image or video"}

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
