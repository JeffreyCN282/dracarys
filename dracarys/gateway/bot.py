"""Main Telegram bot handler — the single interface between user and dragon."""

import asyncio
import logging
import threading

import uvicorn
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from dracarys.app import Dracarys
from dracarys.gateway.handlers import handle_text_message, handle_photo, handle_callback
from dracarys.gateway.onboarding import get_onboarding_handler
from dracarys.utils.health import app as health_app, set_oauth_manager

logger = logging.getLogger(__name__)


def start_health_server():
    """Run the FastAPI health/OAuth callback server in a background thread."""
    config = uvicorn.Config(health_app, host="0.0.0.0", port=8080, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    logger.info("Health check / OAuth callback server started on port 8080")


async def connect_command(update, context):
    """Handle /connect — let the user reconnect platforms after onboarding."""
    await update.message.reply_text(
        "To connect or reconnect a platform, run /start to go through setup again.\n"
        "Your existing connections won't be affected."
    )


async def status_command(update, context):
    """Handle /status — show connected platforms."""
    app: Dracarys = context.bot_data["app"]
    connected = await app.get_connected_platforms()
    all_platforms = ["x", "linkedin", "instagram", "tiktok"]
    platform_labels = {"x": "X (Twitter)", "linkedin": "LinkedIn", "instagram": "Instagram", "tiktok": "TikTok"}

    lines = ["Platform status:\n"]
    for p in all_platforms:
        label = platform_labels[p]
        if p in connected:
            lines.append(f"  {label}: Connected")
        elif p in app.platform_adapters:
            lines.append(f"  {label}: Configured but not connected")
        else:
            lines.append(f"  {label}: Not configured")

    await update.message.reply_text("\n".join(lines))


async def run_bot(dracarys_app: Dracarys):
    """Initialize and run the Telegram bot."""
    token = dracarys_app.config["bot"]["telegram_token"]
    if not token:
        logger.error(
            "No Telegram bot token configured. "
            "Set TELEGRAM_BOT_TOKEN in .env or bot.telegram_token in config.yaml"
        )
        return

    # Initialize the application
    await dracarys_app.initialize()

    # Wire OAuth manager into the callback server
    set_oauth_manager(dracarys_app.oauth_manager)

    # Start health check / OAuth callback server
    start_health_server()

    # Build the Telegram bot
    application = Application.builder().token(token).build()

    # Store the Dracarys app instance for handlers to access
    application.bot_data["app"] = dracarys_app

    # Register handlers (order matters — first match wins)
    # 1. Onboarding conversation (handles /start and the guided platform connection flow)
    application.add_handler(get_onboarding_handler())

    # 2. Utility commands
    application.add_handler(CommandHandler("connect", connect_command))
    application.add_handler(CommandHandler("status", status_command))

    # 3. Callback queries (inline button presses — approval flow)
    application.add_handler(CallbackQueryHandler(handle_callback))

    # 4. Photo messages
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    # 5. Text messages (catch-all for non-onboarding text)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))

    # Start polling
    logger.info("Dracarys Telegram bot starting...")
    await application.initialize()
    await application.start()
    await application.updater.start_polling(drop_pending_updates=True)

    logger.info("Dracarys is listening. Say the word.")

    # Keep running until interrupted
    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        await application.updater.stop()
        await application.stop()
        await application.shutdown()
        await dracarys_app.shutdown()
