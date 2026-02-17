"""Health check endpoint and OAuth callback server."""

import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

logger = logging.getLogger(__name__)

app = FastAPI(title="Dracarys", docs_url=None, redoc_url=None)

# The OAuthManager instance is set by the bot at startup
_oauth_manager = None


def set_oauth_manager(manager):
    """Called by bot.py to wire the OAuthManager into the callback server."""
    global _oauth_manager
    _oauth_manager = manager


SUCCESS_HTML = """<!DOCTYPE html>
<html>
<head><title>Dracarys</title></head>
<body style="font-family:sans-serif;text-align:center;padding:60px;">
<h1>Connected to {platform}!</h1>
<p>You can close this window and return to Telegram.</p>
</body>
</html>"""

ERROR_HTML = """<!DOCTYPE html>
<html>
<head><title>Dracarys</title></head>
<body style="font-family:sans-serif;text-align:center;padding:60px;">
<h1>Authorization failed</h1>
<p>{error}</p>
<p>Return to Telegram and try again.</p>
</body>
</html>"""


@app.get("/health")
async def health_check():
    return {"status": "alive", "service": "dracarys"}


@app.get("/auth/{platform}/callback")
async def oauth_callback(platform: str, code: str = "", state: str = "", error: str = ""):
    """OAuth callback handler for platform authorization.

    Receives the authorization code from the platform's OAuth redirect,
    signals the OAuthManager, and shows a user-friendly page.
    """
    if error:
        logger.warning("OAuth error for %s: %s", platform, error)
        if _oauth_manager and state:
            await _oauth_manager.complete_auth(state, {"error": error})
        return HTMLResponse(ERROR_HTML.format(error=error))

    if not code or not state:
        return HTMLResponse(ERROR_HTML.format(error="Missing authorization code or state."))

    if not _oauth_manager:
        logger.error("OAuth callback received but no OAuthManager configured")
        return HTMLResponse(ERROR_HTML.format(error="Server not ready. Please try again."))

    pending = _oauth_manager.get_pending(state)
    if not pending:
        return HTMLResponse(ERROR_HTML.format(error="Authorization expired or invalid. Please try again from Telegram."))

    # Pass the code back to the waiting auth flow
    await _oauth_manager.complete_auth(state, {
        "code": code,
        "state": state,
        "platform": platform,
        "code_verifier": pending.code_verifier,
    })

    platform_labels = {
        "x": "X (Twitter)",
        "linkedin": "LinkedIn",
        "instagram": "Instagram",
        "tiktok": "TikTok",
    }
    label = platform_labels.get(platform, platform)
    return HTMLResponse(SUCCESS_HTML.format(platform=label))
