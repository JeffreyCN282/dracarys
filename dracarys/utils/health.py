"""Health check endpoint and OAuth callback server."""

import logging

from fastapi import FastAPI

logger = logging.getLogger(__name__)

app = FastAPI(title="Dracarys", docs_url=None, redoc_url=None)


@app.get("/health")
async def health_check():
    return {"status": "alive", "service": "dracarys"}


@app.get("/auth/{platform}/callback")
async def oauth_callback(platform: str, code: str = "", state: str = ""):
    """OAuth callback handler for platform authorization.

    The actual token exchange is handled asynchronously — this endpoint
    just captures the authorization code and signals the bot.
    """
    # TODO: Week 2 — implement per-platform OAuth token exchange
    logger.info("OAuth callback received for %s", platform)
    return {
        "message": f"Authorization received for {platform}. You can close this window and return to Telegram."
    }
