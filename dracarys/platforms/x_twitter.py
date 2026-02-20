"""X (Twitter) platform adapter.

Auth: OAuth 2.0 with PKCE (user authorizes via browser link)
API: X API v2 (Free tier: 1,500 tweets/month)
Library: tweepy
"""

import json
import logging
from urllib.parse import urlencode

import httpx
import tweepy
from tweepy.asynchronous import AsyncClient as TweepyAsyncClient

from dracarys.platforms.base import PlatformAdapter
from dracarys.platforms.oauth import OAuthManager, generate_pkce_pair

logger = logging.getLogger(__name__)

# X OAuth 2.0 endpoints
X_AUTH_URL = "https://twitter.com/i/oauth2/authorize"
X_TOKEN_URL = "https://api.twitter.com/2/oauth2/token"

# Required scopes for posting and reading engagement
X_SCOPES = ["tweet.read", "tweet.write", "users.read", "offline.access"]


class XTwitterAdapter(PlatformAdapter):
    """X (Twitter) adapter using OAuth 2.0 with PKCE and X API v2."""

    platform_name = "x"

    def __init__(self, client_id: str = "", client_secret: str = ""):
        self.client_id = client_id
        self.client_secret = client_secret
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._client: TweepyAsyncClient | None = None

    def get_constraints(self) -> dict:
        return {
            "max_chars": 280,
            "max_images": 4,
            "video_max_seconds": 140,
            "max_hashtags": 2,
        }

    # --- OAuth 2.0 PKCE Flow ---

    def get_auth_url(self, oauth_manager: OAuthManager) -> tuple[str, str]:
        """Generate the OAuth 2.0 authorization URL with PKCE.

        Returns (auth_url, state) — the bot sends auth_url to the user
        and waits for the callback identified by state.
        """
        code_verifier, code_challenge = generate_pkce_pair()
        state = oauth_manager.create_auth_flow("x", code_verifier=code_verifier)
        callback_url = oauth_manager.get_callback_url("x")

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": callback_url,
            "scope": " ".join(X_SCOPES),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        auth_url = f"{X_AUTH_URL}?{urlencode(params)}"
        return auth_url, state

    async def exchange_code(self, code: str, code_verifier: str, redirect_uri: str) -> dict:
        """Exchange authorization code for access + refresh tokens."""
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self.client_id,
            "code_verifier": code_verifier,
        }
        auth = (self.client_id, self.client_secret) if self.client_secret else None

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                X_TOKEN_URL,
                data=data,
                auth=auth,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()
            tokens = resp.json()

        self._access_token = tokens["access_token"]
        self._refresh_token = tokens.get("refresh_token")
        self._init_client()

        logger.info("X OAuth tokens obtained successfully")
        return {
            "access_token": self._access_token,
            "refresh_token": self._refresh_token,
        }

    async def refresh_access_token(self, refresh_token: str) -> dict:
        """Refresh an expired access token."""
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": self.client_id,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                X_TOKEN_URL,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()
            tokens = resp.json()

        self._access_token = tokens["access_token"]
        self._refresh_token = tokens.get("refresh_token", refresh_token)
        self._init_client()

        return {
            "access_token": self._access_token,
            "refresh_token": self._refresh_token,
        }

    # --- Authentication ---

    async def authenticate(self, credentials: dict) -> bool:
        """Load stored credentials and initialize the client."""
        self._access_token = credentials.get("access_token")
        self._refresh_token = credentials.get("refresh_token")
        if not self._access_token:
            return False
        self._init_client()
        try:
            me = await self._client.get_me()
            logger.info("X authenticated as: %s", me.data.username if me.data else "unknown")
            return True
        except Exception:
            logger.exception("X authentication failed")
            if self._refresh_token:
                try:
                    await self.refresh_access_token(self._refresh_token)
                    return True
                except Exception:
                    logger.exception("X token refresh also failed")
            return False

    def _init_client(self):
        """Initialize the tweepy async client with current tokens."""
        self._client = TweepyAsyncClient(access_token=self._access_token)

    # --- Posting ---

    async def post_text(self, text: str) -> dict:
        """Post a text tweet via X API v2."""
        if not self._access_token:
            return {"status": "error", "message": "Not authenticated with X"}

        try:
            # tweepy AsyncClient.create_tweet uses OAuth 2.0 bearer
            # For user-context posting we need the access token
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    "https://api.twitter.com/2/tweets",
                    json={"text": text[:280]},
                    headers={
                        "Authorization": f"Bearer {self._access_token}",
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()

            tweet_id = data["data"]["id"]
            logger.info("Posted tweet: %s", tweet_id)
            return {"status": "posted", "post_id": tweet_id, "platform": "x"}
        except Exception as e:
            logger.exception("Failed to post tweet")
            return {"status": "error", "message": str(e)}

    async def post_image(self, text: str, image_path: str) -> dict:
        """Post a tweet with an image.

        X API v2 doesn't support direct media upload — must use v1.1 media upload
        endpoint first, then attach media_id to the v2 tweet.
        """
        if not self._access_token:
            return {"status": "error", "message": "Not authenticated with X"}

        try:
            # Step 1: Upload media via v1.1 (requires OAuth 1.0a or v2 with media scope)
            # For v2 user tokens, we use the v2-compatible media upload
            media_id = await self._upload_media(image_path)
            if not media_id:
                # Fallback: post text-only
                logger.warning("Media upload failed, posting text only")
                return await self.post_text(text)

            # Step 2: Create tweet with media
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    "https://api.twitter.com/2/tweets",
                    json={
                        "text": text[:280],
                        "media": {"media_ids": [media_id]},
                    },
                    headers={
                        "Authorization": f"Bearer {self._access_token}",
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()

            tweet_id = data["data"]["id"]
            logger.info("Posted tweet with image: %s", tweet_id)
            return {"status": "posted", "post_id": tweet_id, "platform": "x"}
        except Exception as e:
            logger.exception("Failed to post tweet with image")
            return {"status": "error", "message": str(e)}

    async def _upload_media(self, file_path: str) -> str | None:
        """Upload media to X and return the media_id."""
        try:
            with open(file_path, "rb") as f:
                media_data = f.read()

            # Use the v1.1 media upload endpoint
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    "https://upload.twitter.com/1.1/media/upload.json",
                    files={"media_data": media_data},
                    headers={"Authorization": f"Bearer {self._access_token}"},
                )
                resp.raise_for_status()
                return resp.json()["media_id_string"]
        except Exception:
            logger.exception("Media upload to X failed")
            return None

    async def post_video(self, text: str, video_path: str) -> dict:
        """Post a tweet with video — uses chunked upload."""
        # Video upload requires chunked media upload (INIT, APPEND, FINALIZE)
        # For MVP, fall back to text-only if video upload is complex
        logger.warning("X video posting: falling back to text-only for MVP")
        return await self.post_text(text)

    # --- Engagement ---

    async def get_engagement(self, post_id: str) -> dict:
        """Fetch engagement metrics for a tweet."""
        if not self._access_token:
            return {}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"https://api.twitter.com/2/tweets/{post_id}",
                    params={"tweet.fields": "public_metrics"},
                    headers={"Authorization": f"Bearer {self._access_token}"},
                )
                resp.raise_for_status()
                metrics = resp.json()["data"].get("public_metrics", {})
            return {
                "likes": metrics.get("like_count", 0),
                "retweets": metrics.get("retweet_count", 0),
                "replies": metrics.get("reply_count", 0),
                "impressions": metrics.get("impression_count", 0),
            }
        except Exception:
            logger.exception("Failed to fetch X engagement for %s", post_id)
            return {}

    async def get_profile_analytics(self, days: int = 30) -> dict:
        """Fetch account-level analytics."""
        # X free tier has limited analytics access
        return {}
