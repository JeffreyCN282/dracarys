"""TikTok platform adapter.

Auth: OAuth 2.0 (TikTok Login Kit)
API: TikTok Content Posting API
Library: httpx

Note: TikTok requires developer app approval which can take days.
This should be the LAST platform in onboarding. Offer to skip.
"""

import asyncio
import logging
from urllib.parse import urlencode

import httpx

from dracarys.platforms.base import PlatformAdapter
from dracarys.platforms.oauth import OAuthManager

logger = logging.getLogger(__name__)

# TikTok OAuth endpoints
TT_AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TT_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TT_API_BASE = "https://open.tiktokapis.com/v2"

# Scopes for content posting
TT_SCOPES = ["user.info.basic", "video.publish", "video.upload"]


class TikTokAdapter(PlatformAdapter):
    """TikTok adapter using Login Kit OAuth 2.0 and Content Posting API.

    Publishing flow:
    1. Initialize a video upload (get upload URL)
    2. Upload the video binary to the provided URL
    3. Publish with title/description
    """

    platform_name = "tiktok"

    def __init__(self, client_key: str = "", client_secret: str = ""):
        self.client_key = client_key  # TikTok calls it "client_key" not "client_id"
        self.client_secret = client_secret
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._open_id: str | None = None

    def get_constraints(self) -> dict:
        return {
            "max_chars": 300,
            "max_images": 0,
            "video_max_seconds": 600,
            "max_hashtags": 5,
        }

    # --- OAuth 2.0 Flow ---

    def get_auth_url(self, oauth_manager: OAuthManager) -> tuple[str, str]:
        """Generate the TikTok OAuth authorization URL."""
        state = oauth_manager.create_auth_flow("tiktok")
        callback_url = oauth_manager.get_callback_url("tiktok")

        params = {
            "client_key": self.client_key,
            "redirect_uri": callback_url,
            "scope": ",".join(TT_SCOPES),
            "response_type": "code",
            "state": state,
        }
        auth_url = f"{TT_AUTH_URL}?{urlencode(params)}"
        return auth_url, state

    async def exchange_code(self, code: str, redirect_uri: str) -> dict:
        """Exchange authorization code for access + refresh tokens."""
        payload = {
            "client_key": self.client_key,
            "client_secret": self.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                TT_TOKEN_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            resp.raise_for_status()
            data = resp.json()

        self._access_token = data["access_token"]
        self._refresh_token = data.get("refresh_token")
        self._open_id = data.get("open_id")

        logger.info("TikTok OAuth tokens obtained, open_id: %s", self._open_id)
        return {
            "access_token": self._access_token,
            "refresh_token": self._refresh_token,
            "open_id": self._open_id,
        }

    async def refresh_access_token(self, refresh_token: str) -> dict:
        """Refresh an expired TikTok access token."""
        payload = {
            "client_key": self.client_key,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                TT_TOKEN_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            resp.raise_for_status()
            data = resp.json()

        self._access_token = data["access_token"]
        self._refresh_token = data.get("refresh_token", refresh_token)
        return {
            "access_token": self._access_token,
            "refresh_token": self._refresh_token,
        }

    def _auth_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        }

    # --- Authentication ---

    async def authenticate(self, credentials: dict) -> bool:
        """Load stored credentials."""
        self._access_token = credentials.get("access_token")
        self._refresh_token = credentials.get("refresh_token")
        self._open_id = credentials.get("open_id")
        if not self._access_token:
            return False
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{TT_API_BASE}/user/info/",
                    params={"fields": "display_name,avatar_url"},
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                data = resp.json().get("data", {}).get("user", {})
            logger.info("TikTok authenticated as: %s", data.get("display_name"))
            return True
        except Exception:
            logger.exception("TikTok authentication failed")
            if self._refresh_token:
                try:
                    await self.refresh_access_token(self._refresh_token)
                    return True
                except Exception:
                    logger.exception("TikTok token refresh also failed")
            return False

    # --- Posting ---

    async def post_text(self, text: str) -> dict:
        """TikTok does not support text-only posts."""
        return {"status": "error", "message": "TikTok requires video content"}

    async def post_image(self, text: str, image_path: str) -> dict:
        """Post a photo to TikTok using Photo Mode.

        TikTok photo posts are published as photo mode posts via the Content Posting API.
        """
        if not self._access_token:
            return {"status": "error", "message": "Not authenticated with TikTok"}

        try:
            # Step 1: Initialize photo upload
            init_payload = {
                "post_info": {
                    "title": text[:300],
                    "privacy_level": "PUBLIC_TO_EVERYONE",
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "photo_count": 1,
                },
                "media_type": "PHOTO",
            }

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{TT_API_BASE}/post/publish/content/init/",
                    json=init_payload,
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                data = resp.json().get("data", {})

            publish_id = data.get("publish_id")
            upload_url = data.get("upload_url")

            if not upload_url:
                return {"status": "error", "message": "TikTok did not return an upload URL"}

            # Step 2: Upload the photo
            with open(image_path, "rb") as f:
                photo_data = f.read()

            async with httpx.AsyncClient() as client:
                resp = await client.put(
                    upload_url,
                    content=photo_data,
                    headers={
                        "Content-Type": "image/jpeg",
                        "Content-Range": f"bytes 0-{len(photo_data)-1}/{len(photo_data)}",
                    },
                )
                resp.raise_for_status()

            logger.info("Posted photo to TikTok, publish_id: %s", publish_id)
            return {"status": "posted", "post_id": publish_id or "", "platform": "tiktok"}
        except Exception as e:
            logger.exception("Failed to post photo to TikTok")
            return {"status": "error", "message": str(e)}

    async def post_video(self, text: str, video_path: str) -> dict:
        """Post a video to TikTok via the Content Posting API.

        Flow: init upload -> upload video binary -> TikTok processes and publishes.
        """
        if not self._access_token:
            return {"status": "error", "message": "Not authenticated with TikTok"}

        try:
            import os
            video_size = os.path.getsize(video_path)

            # Step 1: Initialize video upload
            init_payload = {
                "post_info": {
                    "title": text[:300],
                    "privacy_level": "PUBLIC_TO_EVERYONE",
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": video_size,  # Single chunk for files < 64MB
                    "total_chunk_count": 1,
                },
            }

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{TT_API_BASE}/post/publish/video/init/",
                    json=init_payload,
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                data = resp.json().get("data", {})

            publish_id = data.get("publish_id")
            upload_url = data.get("upload_url")

            if not upload_url:
                return {"status": "error", "message": "TikTok did not return an upload URL"}

            # Step 2: Upload the video
            with open(video_path, "rb") as f:
                video_data = f.read()

            async with httpx.AsyncClient(timeout=300) as client:
                resp = await client.put(
                    upload_url,
                    content=video_data,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Range": f"bytes 0-{video_size-1}/{video_size}",
                    },
                )
                resp.raise_for_status()

            # Step 3: Check publish status
            post_id = await self._wait_for_publish(publish_id)

            logger.info("Posted video to TikTok, publish_id: %s", publish_id)
            return {"status": "posted", "post_id": post_id or publish_id or "", "platform": "tiktok"}
        except Exception as e:
            logger.exception("Failed to post video to TikTok")
            return {"status": "error", "message": str(e)}

    async def _wait_for_publish(self, publish_id: str, max_attempts: int = 15) -> str | None:
        """Poll TikTok for publish completion status."""
        for _ in range(max_attempts):
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        f"{TT_API_BASE}/post/publish/status/fetch/",
                        json={"publish_id": publish_id},
                        headers=self._auth_headers(),
                    )
                    resp.raise_for_status()
                    data = resp.json().get("data", {})

                status = data.get("status")
                if status == "PUBLISH_COMPLETE":
                    return data.get("publicaly_available_post_id", [None])[0]
                elif status in ("FAILED", "PUBLISH_FAILED"):
                    logger.error("TikTok publish failed for %s: %s", publish_id, data)
                    return None
            except Exception:
                pass

            await asyncio.sleep(3)
        return None

    # --- Engagement ---

    async def get_engagement(self, post_id: str) -> dict:
        """Fetch engagement metrics for a TikTok video."""
        if not self._access_token:
            return {}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{TT_API_BASE}/video/query/",
                    json={
                        "filters": {"video_ids": [post_id]},
                        "fields": ["like_count", "comment_count", "share_count", "view_count"],
                    },
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                videos = resp.json().get("data", {}).get("videos", [])

            if videos:
                v = videos[0]
                return {
                    "likes": v.get("like_count", 0),
                    "comments": v.get("comment_count", 0),
                    "shares": v.get("share_count", 0),
                    "views": v.get("view_count", 0),
                }
        except Exception:
            logger.exception("Failed to fetch TikTok engagement for %s", post_id)
        return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        return {}
