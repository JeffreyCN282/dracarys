"""Health check endpoint, OAuth callback server, and WhatsApp webhook."""

import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

logger = logging.getLogger(__name__)

app = FastAPI(title="Dracarys", docs_url=None, redoc_url=None)

# The OAuthManager instance is set by the bot at startup
_oauth_manager = None

# The WhatsApp gateway instance is set at startup
_whatsapp_gateway = None


def set_oauth_manager(manager):
    """Called by bot.py to wire the OAuthManager into the callback server."""
    global _oauth_manager
    _oauth_manager = manager


def set_whatsapp_gateway(gateway):
    """Called by __main__.py to wire the WhatsApp gateway into the webhook server."""
    global _whatsapp_gateway
    _whatsapp_gateway = gateway


SUCCESS_HTML = """<!DOCTYPE html>
<html>
<head><title>Dracarys</title></head>
<body style="font-family:sans-serif;text-align:center;padding:60px;">
<h1>Connected to {platform}!</h1>
<p>You can close this window and return to your chat.</p>
</body>
</html>"""

ERROR_HTML = """<!DOCTYPE html>
<html>
<head><title>Dracarys</title></head>
<body style="font-family:sans-serif;text-align:center;padding:60px;">
<h1>Authorization failed</h1>
<p>{error}</p>
<p>Return to your chat and try again.</p>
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


# --- WhatsApp Webhook ---


@app.get("/webhook/whatsapp")
async def whatsapp_webhook_verify(request: Request):
    """WhatsApp webhook verification (subscription challenge)."""
    if not _whatsapp_gateway:
        return PlainTextResponse(content="WhatsApp gateway not configured", status_code=503)

    params = request.query_params
    mode = params.get("hub.mode", "")
    token = params.get("hub.verify_token", "")
    challenge = params.get("hub.challenge", "")

    result = _whatsapp_gateway.verify_webhook(mode, token, challenge)
    if result is not None:
        return PlainTextResponse(content=result, status_code=200)
    return PlainTextResponse(content="Verification failed", status_code=403)


@app.post("/webhook/whatsapp")
async def whatsapp_webhook_incoming(request: Request):
    """Handle incoming WhatsApp messages.

    Returns 200 immediately and processes the message asynchronously
    (WhatsApp requires acknowledgement within 5 seconds).
    """
    if not _whatsapp_gateway:
        return {"error": "WhatsApp gateway not configured"}

    body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not _whatsapp_gateway.verify_signature(body, signature):
        logger.warning("WhatsApp webhook: invalid signature")
        return PlainTextResponse(content="Invalid signature", status_code=403)

    payload = await request.json()

    # Process asynchronously so we return 200 quickly
    asyncio.create_task(_whatsapp_gateway.handle_webhook(payload))

    return {"status": "ok"}
