"""Shared OAuth infrastructure for all platform adapters.

Handles state generation, pending authorization tracking, and callback coordination
between the FastAPI callback server and the Telegram conversation flow.
"""

import asyncio
import hashlib
import logging
import os
import secrets
import time
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# PKCE helpers (used by X and TikTok)


def generate_pkce_pair() -> tuple[str, str]:
    """Generate a PKCE code_verifier and code_challenge pair."""
    code_verifier = secrets.token_urlsafe(64)[:128]
    digest = hashlib.sha256(code_verifier.encode()).digest()
    import base64
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return code_verifier, code_challenge


@dataclass
class PendingAuth:
    """Tracks a pending OAuth authorization flow."""
    platform: str
    state: str
    code_verifier: str | None = None  # For PKCE flows
    created_at: float = field(default_factory=time.time)
    result: dict | None = None
    event: asyncio.Event = field(default_factory=asyncio.Event)


class OAuthManager:
    """Manages OAuth flows across all platforms.

    Coordinates between:
    - The Telegram bot (initiates auth, waits for completion)
    - The FastAPI callback server (receives redirects, exchanges tokens)
    - The platform adapters (provide URLs, exchange codes)
    """

    def __init__(self, callback_base_url: str = "http://localhost:8080"):
        self.callback_base_url = callback_base_url.rstrip("/")
        self._pending: dict[str, PendingAuth] = {}  # state -> PendingAuth
        self._timeout = 300  # 5 minutes to complete OAuth

    def get_callback_url(self, platform: str) -> str:
        """Get the OAuth callback URL for a platform."""
        return f"{self.callback_base_url}/auth/{platform}/callback"

    def create_auth_flow(self, platform: str, code_verifier: str | None = None) -> str:
        """Register a new pending auth flow. Returns the state parameter."""
        state = secrets.token_urlsafe(32)
        self._pending[state] = PendingAuth(
            platform=platform,
            state=state,
            code_verifier=code_verifier,
        )
        self._cleanup_expired()
        return state

    def get_pending(self, state: str) -> PendingAuth | None:
        """Look up a pending auth by state parameter."""
        return self._pending.get(state)

    async def complete_auth(self, state: str, result: dict):
        """Called by the callback server when OAuth redirect is received."""
        pending = self._pending.get(state)
        if not pending:
            logger.warning("OAuth callback for unknown state: %s", state)
            return
        pending.result = result
        pending.event.set()
        logger.info("OAuth flow completed for %s", pending.platform)

    async def wait_for_auth(self, state: str) -> dict | None:
        """Wait for an OAuth flow to complete. Returns the result or None on timeout."""
        pending = self._pending.get(state)
        if not pending:
            return None
        try:
            await asyncio.wait_for(pending.event.wait(), timeout=self._timeout)
            result = pending.result
            del self._pending[state]
            return result
        except asyncio.TimeoutError:
            logger.warning("OAuth flow timed out for %s (state=%s)", pending.platform, state)
            self._pending.pop(state, None)
            return None

    def _cleanup_expired(self):
        """Remove auth flows older than timeout."""
        now = time.time()
        expired = [
            s for s, p in self._pending.items()
            if now - p.created_at > self._timeout
        ]
        for s in expired:
            del self._pending[s]
