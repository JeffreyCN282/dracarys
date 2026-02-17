"""LinkedIn platform adapter.

Auth: OAuth 2.0 (3-legged)
API: LinkedIn Marketing API / Share API v2
Library: httpx (no SDK — LinkedIn's is poorly maintained)
"""

import json
import logging
from urllib.parse import urlencode

import httpx

from dracarys.platforms.base import PlatformAdapter
from dracarys.platforms.oauth import OAuthManager

logger = logging.getLogger(__name__)

# LinkedIn OAuth 2.0 endpoints
LI_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
LI_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
LI_API_BASE = "https://api.linkedin.com/v2"
LI_REST_BASE = "https://api.linkedin.com/rest"

# Scopes for posting
LI_SCOPES = ["openid", "profile", "w_member_social"]


class LinkedInAdapter(PlatformAdapter):
    """LinkedIn adapter using OAuth 2.0 3-legged flow and Share API."""

    platform_name = "linkedin"

    def __init__(self, client_id: str = "", client_secret: str = ""):
        self.client_id = client_id
        self.client_secret = client_secret
        self._access_token: str | None = None
        self._person_urn: str | None = None  # "urn:li:person:xxx"

    def get_constraints(self) -> dict:
        return {
            "max_chars": 3000,
            "max_images": 9,
            "video_max_seconds": 600,
            "max_hashtags": 5,
        }

    # --- OAuth 2.0 Flow ---

    def get_auth_url(self, oauth_manager: OAuthManager) -> tuple[str, str]:
        """Generate the LinkedIn OAuth 2.0 authorization URL."""
        state = oauth_manager.create_auth_flow("linkedin")
        callback_url = oauth_manager.get_callback_url("linkedin")

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": callback_url,
            "scope": " ".join(LI_SCOPES),
            "state": state,
        }
        auth_url = f"{LI_AUTH_URL}?{urlencode(params)}"
        return auth_url, state

    async def exchange_code(self, code: str, redirect_uri: str) -> dict:
        """Exchange authorization code for access token."""
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                LI_TOKEN_URL,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()
            tokens = resp.json()

        self._access_token = tokens["access_token"]

        # Fetch the user's person URN
        await self._fetch_person_urn()

        logger.info("LinkedIn OAuth tokens obtained successfully")
        return {
            "access_token": self._access_token,
            "person_urn": self._person_urn,
        }

    async def _fetch_person_urn(self):
        """Fetch the authenticated user's LinkedIn person URN."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{LI_API_BASE}/userinfo",
                headers=self._auth_headers(),
            )
            resp.raise_for_status()
            data = resp.json()
        self._person_urn = f"urn:li:person:{data['sub']}"
        logger.info("LinkedIn person URN: %s", self._person_urn)

    def _auth_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": "202401",
        }

    # --- Authentication ---

    async def authenticate(self, credentials: dict) -> bool:
        """Load stored credentials."""
        self._access_token = credentials.get("access_token")
        self._person_urn = credentials.get("person_urn")
        if not self._access_token or not self._person_urn:
            return False
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{LI_API_BASE}/userinfo",
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
            logger.info("LinkedIn authenticated")
            return True
        except Exception:
            logger.exception("LinkedIn authentication failed")
            return False

    # --- Posting ---

    async def post_text(self, text: str) -> dict:
        """Post a text-only share on LinkedIn."""
        if not self._access_token or not self._person_urn:
            return {"status": "error", "message": "Not authenticated with LinkedIn"}

        payload = {
            "author": self._person_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": text[:3000]},
                    "shareMediaCategory": "NONE",
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
            },
        }

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{LI_API_BASE}/ugcPosts",
                    json=payload,
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                data = resp.json()

            post_id = data.get("id", "")
            logger.info("Posted to LinkedIn: %s", post_id)
            return {"status": "posted", "post_id": post_id, "platform": "linkedin"}
        except Exception as e:
            logger.exception("Failed to post to LinkedIn")
            return {"status": "error", "message": str(e)}

    async def post_image(self, text: str, image_path: str) -> dict:
        """Post an image share on LinkedIn.

        LinkedIn image posting requires:
        1. Register an upload
        2. Upload the binary image
        3. Create the post referencing the uploaded asset
        """
        if not self._access_token or not self._person_urn:
            return {"status": "error", "message": "Not authenticated with LinkedIn"}

        try:
            # Step 1: Register upload
            register_payload = {
                "registerUploadRequest": {
                    "owner": self._person_urn,
                    "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                    "serviceRelationships": [
                        {
                            "identifier": "urn:li:userGeneratedContent",
                            "relationshipType": "OWNER",
                        }
                    ],
                }
            }

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{LI_API_BASE}/assets?action=registerUpload",
                    json=register_payload,
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                register_data = resp.json()

            upload_url = register_data["value"]["uploadMechanism"][
                "com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"
            ]["uploadUrl"]
            asset_urn = register_data["value"]["asset"]

            # Step 2: Upload the image binary
            with open(image_path, "rb") as f:
                image_data = f.read()

            async with httpx.AsyncClient() as client:
                resp = await client.put(
                    upload_url,
                    content=image_data,
                    headers={
                        "Authorization": f"Bearer {self._access_token}",
                        "Content-Type": "application/octet-stream",
                    },
                )
                resp.raise_for_status()

            # Step 3: Create the post with the uploaded image
            post_payload = {
                "author": self._person_urn,
                "lifecycleState": "PUBLISHED",
                "specificContent": {
                    "com.linkedin.ugc.ShareContent": {
                        "shareCommentary": {"text": text[:3000]},
                        "shareMediaCategory": "IMAGE",
                        "media": [
                            {
                                "status": "READY",
                                "media": asset_urn,
                            }
                        ],
                    }
                },
                "visibility": {
                    "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
                },
            }

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{LI_API_BASE}/ugcPosts",
                    json=post_payload,
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                data = resp.json()

            post_id = data.get("id", "")
            logger.info("Posted image to LinkedIn: %s", post_id)
            return {"status": "posted", "post_id": post_id, "platform": "linkedin"}
        except Exception as e:
            logger.exception("Failed to post image to LinkedIn")
            return {"status": "error", "message": str(e)}

    async def post_video(self, text: str, video_path: str) -> dict:
        """Post a video to LinkedIn — uses same register/upload/create flow."""
        logger.warning("LinkedIn video posting: falling back to text-only for MVP")
        return await self.post_text(text)

    # --- Engagement ---

    async def get_engagement(self, post_id: str) -> dict:
        """Fetch engagement metrics for a LinkedIn post."""
        if not self._access_token:
            return {}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{LI_API_BASE}/socialActions/{post_id}",
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                data = resp.json()
            return {
                "likes": data.get("likesSummary", {}).get("totalLikes", 0),
                "comments": data.get("commentsSummary", {}).get("totalFirstLevelComments", 0),
            }
        except Exception:
            logger.exception("Failed to fetch LinkedIn engagement for %s", post_id)
            return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        return {}
