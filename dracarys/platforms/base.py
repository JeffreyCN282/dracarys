"""Base class for all platform adapters."""


class PlatformAdapter:
    """Base class for all social media platform adapters."""

    platform_name: str = ""

    async def authenticate(self, credentials: dict) -> bool:
        """Connect to platform with user credentials."""
        raise NotImplementedError

    async def post_text(self, text: str) -> dict:
        """Post text-only content."""
        raise NotImplementedError

    async def post_image(self, text: str, image_path: str) -> dict:
        """Post image with caption."""
        raise NotImplementedError

    async def post_video(self, text: str, video_path: str) -> dict:
        """Post video with caption."""
        raise NotImplementedError

    async def get_engagement(self, post_id: str) -> dict:
        """Fetch engagement metrics for a post."""
        raise NotImplementedError

    async def get_profile_analytics(self, days: int = 30) -> dict:
        """Fetch account-level analytics."""
        raise NotImplementedError

    def get_constraints(self) -> dict:
        """Return platform-specific limits."""
        raise NotImplementedError
