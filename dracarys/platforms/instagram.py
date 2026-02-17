"""Instagram platform adapter.

Auth: Facebook/Meta OAuth via Instagram Graph API
API: Instagram Graph API (requires Facebook Business account linked to IG Business/Creator)
Library: httpx

Note: This is the most complex platform to connect. The onboarding flow must guide
the user through linking a Facebook Page to an Instagram Business/Creator account.
"""

import asyncio
import logging
from urllib.parse import urlencode

import httpx

from dracarys.platforms.base import PlatformAdapter
from dracarys.platforms.oauth import OAuthManager

logger = logging.getLogger(__name__)

# Facebook/Meta OAuth endpoints
FB_AUTH_URL = "https://www.facebook.com/v21.0/dialog/oauth"
FB_TOKEN_URL = "https://graph.facebook.com/v21.0/oauth/access_token"
FB_GRAPH_URL = "https://graph.facebook.com/v21.0"

# Scopes needed for Instagram publishing
IG_SCOPES = [
    "instagram_basic",
    "instagram_content_publish",
    "pages_show_list",
    "pages_read_engagement",
]


class InstagramAdapter(PlatformAdapter):
    """Instagram adapter using Graph API via Facebook/Meta OAuth.

    Publishing flow:
    1. User authenticates via Facebook OAuth
    2. We discover their Facebook Pages
    3. We find the Instagram Business Account linked to a Page
    4. We publish via the Instagram Content Publishing API:
       a. Create a media container (with image URL or video URL)
       b. Publish the container
    """

    platform_name = "instagram"

    def __init__(self, app_id: str = "", app_secret: str = ""):
        self.app_id = app_id
        self.app_secret = app_secret
        self._access_token: str | None = None
        self._ig_user_id: str | None = None  # Instagram Business Account ID
        self._page_id: str | None = None

    def get_constraints(self) -> dict:
        return {
            "max_chars": 2200,
            "max_images": 10,
            "video_max_seconds": 90,
            "max_hashtags": 15,
        }

    # --- OAuth Flow ---

    def get_auth_url(self, oauth_manager: OAuthManager) -> tuple[str, str]:
        """Generate the Facebook OAuth authorization URL for Instagram access."""
        state = oauth_manager.create_auth_flow("instagram")
        callback_url = oauth_manager.get_callback_url("instagram")

        params = {
            "client_id": self.app_id,
            "redirect_uri": callback_url,
            "scope": ",".join(IG_SCOPES),
            "response_type": "code",
            "state": state,
        }
        auth_url = f"{FB_AUTH_URL}?{urlencode(params)}"
        return auth_url, state

    async def exchange_code(self, code: str, redirect_uri: str) -> dict:
        """Exchange the Facebook auth code for a long-lived access token."""
        # Step 1: Get short-lived token
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                FB_TOKEN_URL,
                params={
                    "client_id": self.app_id,
                    "client_secret": self.app_secret,
                    "redirect_uri": redirect_uri,
                    "code": code,
                },
            )
            resp.raise_for_status()
            short_token = resp.json()["access_token"]

        # Step 2: Exchange for long-lived token (60 days)
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{FB_GRAPH_URL}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": self.app_id,
                    "client_secret": self.app_secret,
                    "fb_exchange_token": short_token,
                },
            )
            resp.raise_for_status()
            self._access_token = resp.json()["access_token"]

        # Step 3: Discover Instagram Business Account
        await self._discover_instagram_account()

        logger.info("Instagram OAuth completed, IG user ID: %s", self._ig_user_id)
        return {
            "access_token": self._access_token,
            "ig_user_id": self._ig_user_id,
            "page_id": self._page_id,
        }

    async def _discover_instagram_account(self):
        """Find the Instagram Business Account linked to the user's Facebook Pages."""
        async with httpx.AsyncClient() as client:
            # Get user's Facebook Pages
            resp = await client.get(
                f"{FB_GRAPH_URL}/me/accounts",
                params={
                    "fields": "id,name,instagram_business_account",
                    "access_token": self._access_token,
                },
            )
            resp.raise_for_status()
            pages = resp.json().get("data", [])

        for page in pages:
            ig_account = page.get("instagram_business_account")
            if ig_account:
                self._page_id = page["id"]
                self._ig_user_id = ig_account["id"]
                logger.info(
                    "Found Instagram account %s linked to page '%s'",
                    self._ig_user_id, page.get("name"),
                )
                return

        if pages:
            # Pages exist but none have Instagram linked
            self._page_id = pages[0]["id"]
            logger.warning(
                "Facebook Page found ('%s') but no Instagram Business Account linked. "
                "User needs to link their Instagram account to this Page.",
                pages[0].get("name"),
            )
        else:
            logger.warning("No Facebook Pages found. User needs a Facebook Page to use Instagram API.")

    # --- Authentication ---

    async def authenticate(self, credentials: dict) -> bool:
        """Load stored credentials."""
        self._access_token = credentials.get("access_token")
        self._ig_user_id = credentials.get("ig_user_id")
        self._page_id = credentials.get("page_id")
        if not self._access_token or not self._ig_user_id:
            return False
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{FB_GRAPH_URL}/{self._ig_user_id}",
                    params={
                        "fields": "username",
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            logger.info("Instagram authenticated as: %s", data.get("username"))
            return True
        except Exception:
            logger.exception("Instagram authentication failed")
            return False

    # --- Posting ---

    async def post_text(self, text: str) -> dict:
        """Instagram does not support text-only posts."""
        return {"status": "error", "message": "Instagram requires an image or video"}

    async def post_image(self, text: str, image_path: str) -> dict:
        """Post an image to Instagram via the Content Publishing API.

        The Graph API requires a publicly accessible image URL, not a file upload.
        For self-hosted setups, we serve the image via the health server temporarily.
        """
        if not self._access_token or not self._ig_user_id:
            return {"status": "error", "message": "Not authenticated with Instagram"}

        try:
            # The Instagram Graph API requires a public image URL.
            # For local/self-hosted, we serve it via the FastAPI server.
            # The image_url should be set by the publisher to a publicly reachable URL.
            # For now, we assume the caller provides a URL or we use a local workaround.
            image_url = image_path
            if not image_path.startswith("http"):
                # In production, this needs to be a public URL.
                # For local dev/testing, this won't work with Instagram's API.
                logger.warning(
                    "Instagram requires a public image URL. Local path '%s' "
                    "won't work with Instagram's API. Set up a public URL.",
                    image_path,
                )
                return {
                    "status": "error",
                    "message": "Instagram requires a publicly accessible image URL. "
                    "Please configure a public callback URL.",
                }

            # Step 1: Create media container
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{FB_GRAPH_URL}/{self._ig_user_id}/media",
                    params={
                        "image_url": image_url,
                        "caption": text[:2200],
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                container_id = resp.json()["id"]

            # Step 2: Wait for container to be ready
            await self._wait_for_container(container_id)

            # Step 3: Publish the container
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{FB_GRAPH_URL}/{self._ig_user_id}/media_publish",
                    params={
                        "creation_id": container_id,
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                post_id = resp.json()["id"]

            logger.info("Posted image to Instagram: %s", post_id)
            return {"status": "posted", "post_id": post_id, "platform": "instagram"}
        except Exception as e:
            logger.exception("Failed to post image to Instagram")
            return {"status": "error", "message": str(e)}

    async def _wait_for_container(self, container_id: str, max_attempts: int = 10):
        """Poll until the media container is ready for publishing."""
        for _ in range(max_attempts):
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{FB_GRAPH_URL}/{container_id}",
                    params={
                        "fields": "status_code",
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                status = resp.json().get("status_code")

            if status == "FINISHED":
                return
            elif status == "ERROR":
                raise RuntimeError(f"Instagram media container failed: {container_id}")

            await asyncio.sleep(2)

        raise TimeoutError(f"Instagram media container not ready after {max_attempts} attempts")

    async def post_video(self, text: str, video_path: str) -> dict:
        """Post a Reel to Instagram.

        Similar to image but uses video_url and media_type=REELS.
        """
        if not self._access_token or not self._ig_user_id:
            return {"status": "error", "message": "Not authenticated with Instagram"}

        if not video_path.startswith("http"):
            return {
                "status": "error",
                "message": "Instagram requires a publicly accessible video URL.",
            }

        try:
            # Step 1: Create Reels container
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{FB_GRAPH_URL}/{self._ig_user_id}/media",
                    params={
                        "video_url": video_path,
                        "caption": text[:2200],
                        "media_type": "REELS",
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                container_id = resp.json()["id"]

            # Step 2: Wait and publish
            await self._wait_for_container(container_id, max_attempts=30)

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{FB_GRAPH_URL}/{self._ig_user_id}/media_publish",
                    params={
                        "creation_id": container_id,
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                post_id = resp.json()["id"]

            logger.info("Posted Reel to Instagram: %s", post_id)
            return {"status": "posted", "post_id": post_id, "platform": "instagram"}
        except Exception as e:
            logger.exception("Failed to post Reel to Instagram")
            return {"status": "error", "message": str(e)}

    # --- Engagement ---

    async def get_engagement(self, post_id: str) -> dict:
        """Fetch engagement metrics for an Instagram post."""
        if not self._access_token:
            return {}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{FB_GRAPH_URL}/{post_id}",
                    params={
                        "fields": "like_count,comments_count,impressions,reach,saved",
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            return {
                "likes": data.get("like_count", 0),
                "comments": data.get("comments_count", 0),
                "impressions": data.get("impressions", 0),
                "reach": data.get("reach", 0),
                "saves": data.get("saved", 0),
            }
        except Exception:
            logger.exception("Failed to fetch Instagram engagement for %s", post_id)
            return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        """Fetch account-level Instagram insights."""
        if not self._access_token or not self._ig_user_id:
            return {}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{FB_GRAPH_URL}/{self._ig_user_id}/insights",
                    params={
                        "metric": "impressions,reach,profile_views",
                        "period": "day",
                        "access_token": self._access_token,
                    },
                )
                resp.raise_for_status()
                return resp.json()
        except Exception:
            logger.exception("Failed to fetch Instagram analytics")
            return {}
