"""Main Telegram bot handler — the single interface between user and dragon."""

import asyncio
import json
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
from dracarys.gateway.handlers import handle_text_message, handle_photo, handle_video, handle_callback
from dracarys.gateway.onboarding import get_onboarding_handler
from dracarys.utils.health import app as health_app, set_oauth_manager

logger = logging.getLogger(__name__)

PLATFORM_LABELS = {
    "x": "X (Twitter)",
    "linkedin": "LinkedIn",
    "instagram": "Instagram",
    "tiktok": "TikTok",
}


def start_health_server():
    """Run the FastAPI health/OAuth callback server in a background thread."""
    config = uvicorn.Config(health_app, host="0.0.0.0", port=8080, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    logger.info("Health check / OAuth callback server started on port 8080")


async def connect_command(update, context):
    """Handle /connect <platform> — trigger OAuth flow for a platform.

    Usage: /connect x | /connect linkedin | /connect instagram | /connect tiktok
    Also responds to plain text like "connect x".
    """
    app: Dracarys = context.bot_data["app"]

    # Parse platform from args ("/connect x") or fall back to help text
    args = context.args
    platform = args[0].lower().strip() if args else None

    # Normalize aliases
    aliases = {"twitter": "x", "ig": "instagram", "tt": "tiktok", "li": "linkedin"}
    if platform in aliases:
        platform = aliases[platform]

    supported = list(PLATFORM_LABELS.keys())
    if not platform or platform not in supported:
        labels = ", ".join(f"`{p}`" for p in supported)
        await update.message.reply_text(
            f"Usage: /connect <platform>\n\nSupported: {labels}\n"
            f"Example: /connect x",
            parse_mode="Markdown",
        )
        return

    label = PLATFORM_LABELS[platform]

    # Check adapter is configured (client_id / app_id present)
    adapter = app.platform_adapters.get(platform)
    if not adapter:
        await update.message.reply_text(
            f"{label} is not configured. Set the API credentials in your "
            f".env file and restart.\n\n"
            f"Needed: {'X_CLIENT_ID, X_CLIENT_SECRET' if platform == 'x' else platform.upper() + ' credentials'}"
        )
        return

    # Generate OAuth URL
    auth_url, state = adapter.get_auth_url(app.oauth_manager)

    await update.message.reply_text(
        f"Tap this link to authorize {label}:\n\n{auth_url}\n\n"
        "I'll confirm the connection here once you approve in the browser. "
        "You have 5 minutes."
    )

    # Wait for callback in background
    asyncio.create_task(_connect_wait_for_auth(
        context.bot, update.effective_chat.id, app, platform, state
    ))


async def _connect_wait_for_auth(bot, chat_id: int, app: Dracarys, platform: str, state: str):
    """Background task: wait for OAuth callback, exchange code, store credentials."""
    label = PLATFORM_LABELS.get(platform, platform)
    result = await app.oauth_manager.wait_for_auth(state)

    if not result or "error" in result:
        error_msg = result.get("error", "Timed out") if result else "Timed out"
        await bot.send_message(
            chat_id,
            f"Failed to connect {label}: {error_msg}. Try again with /connect {platform}",
        )
        return

    try:
        adapter = app.platform_adapters[platform]
        code = result["code"]
        redirect_uri = app.oauth_manager.get_callback_url(platform)

        # X uses PKCE, other platforms don't pass code_verifier
        if platform == "x":
            tokens = await adapter.exchange_code(code, result.get("code_verifier", ""), redirect_uri)
        else:
            tokens = await adapter.exchange_code(code, redirect_uri)

        # Encrypt and store
        creds_json = json.dumps(tokens)
        encrypted = app.credentials.encrypt(creds_json)
        await app.store.save_platform(platform, encrypted)

        # Reload credentials into the adapter so it's immediately usable
        await adapter.authenticate(tokens)

        await bot.send_message(chat_id, f"{label} is now connected!")
        logger.info("Platform %s connected via /connect", platform)

    except Exception as e:
        logger.exception("Failed to exchange OAuth code for %s", platform)
        await bot.send_message(
            chat_id,
            f"Couldn't finish connecting {label}: {e}\nTry again with /connect {platform}",
        )


async def status_command(update, context):
    """Handle /status — show connected platforms and auto-post state."""
    app: Dracarys = context.bot_data["app"]
    connected = await app.get_connected_platforms()
    all_platforms = ["x", "linkedin", "instagram", "tiktok"]
    platform_labels = PLATFORM_LABELS

    lines = ["Platform status:\n"]
    for p in all_platforms:
        label = platform_labels[p]
        if p in connected:
            lines.append(f"  {label}: Connected")
        elif p in app.platform_adapters:
            lines.append(f"  {label}: Configured but not connected")
        else:
            lines.append(f"  {label}: Not configured")

    auto_on = await app.scheduler.is_auto_post_enabled()
    lines.append(f"\nAuto-post: {'ON' if auto_on else 'OFF'}")

    pending = app.scheduler.get_pending_jobs()
    if pending:
        lines.append(f"Scheduled posts: {len(pending)}")

    await update.message.reply_text("\n".join(lines))


async def autopost_command(update, context):
    """Handle /autopost — toggle auto-post mode."""
    app: Dracarys = context.bot_data["app"]

    is_on = await app.scheduler.is_auto_post_enabled()

    if is_on:
        await app.scheduler.disable_auto_post()
        await update.message.reply_text(
            "Auto-post mode is now OFF. I'll wait for your instructions before posting."
        )
    else:
        tz = app.config.get("preferences", {}).get("timezone", "America/Chicago")
        # Store the chat ID for proactive messaging
        chat_id = update.effective_chat.id
        await app.store.set_preference("telegram_chat_id", str(chat_id))
        app.scheduler.wire(app, bot=context.bot, chat_id=chat_id)
        await app.scheduler.enable_auto_post(timezone=tz)
        prefs = app.config.get("preferences", {})
        times = ", ".join(prefs.get("posting_times", ["10:00", "14:00", "18:00"]))
        await update.message.reply_text(
            f"Auto-post mode is now ON.\n\n"
            f"I'll generate content daily and post at: {times} ({tz}).\n"
            f"I'll send you a summary each evening at 9 PM.\n\n"
            f"Say /autopost again to turn it off."
        )


async def analytics_command(update, context):
    """Handle /analytics — show performance summary."""
    app: Dracarys = context.bot_data["app"]
    await update.message.reply_text("Crunching the numbers...")

    result = await app.analytics_reporter.execute({
        "question": "Give me a full overview of my recent social media performance.",
        "days": 7,
        "poll_first": True,
    })

    if result["status"] == "success":
        await update.message.reply_text(result["result"])
    else:
        # Fallback to raw data
        summary = await app.analytics.get_detailed_analytics(days=7)
        await update.message.reply_text(summary)


async def scheduled_command(update, context):
    """Handle /scheduled — show pending scheduled posts."""
    app: Dracarys = context.bot_data["app"]
    jobs = app.scheduler.get_pending_jobs()

    if not jobs:
        await update.message.reply_text("No scheduled posts pending.")
        return

    lines = [f"Scheduled posts ({len(jobs)}):\n"]
    for job in jobs:
        args = job.get("args", [])
        platform = args[1] if len(args) > 1 else "?"
        content_preview = (args[2][:60] + "...") if len(args) > 2 and len(args[2]) > 60 else (args[2] if len(args) > 2 else "")
        lines.append(f"  {platform} @ {job['next_run']}")
        if content_preview:
            lines.append(f"    {content_preview}")

    await update.message.reply_text("\n".join(lines))


async def trends_command(update, context):
    """Handle /trends — get content ideas and trend suggestions."""
    app: Dracarys = context.bot_data["app"]
    await update.message.reply_text("Scanning for trends and content ideas...")

    brand = await app.brand_manager.get_profile()
    summary = await app.trend_watcher.get_summary(brand)
    await update.message.reply_text(summary)


async def voice_command(update, context):
    """Handle /voice — show voice profile or enter voice learning mode."""
    app: Dracarys = context.bot_data["app"]

    # If user provided text after /voice, treat as instruction
    args = context.args
    if args:
        arg = " ".join(args).strip().lower()
        if arg == "refresh":
            await update.message.reply_text("Refreshing voice profile from all examples and approved posts...")
            voice_attrs = await app.voice_manager.refresh()
            tone = voice_attrs.get("tone", "your style")
            await update.message.reply_text(f"Voice refreshed. Current tone: {tone}")
            return

    # Show current voice profile
    summary = await app.voice_manager.get_voice_summary()
    await update.message.reply_text(
        summary + "\n\n"
        "To teach me your voice, paste example posts as messages, then say \"done\".\n"
        "To refresh from all data: /voice refresh"
    )
    # Set a flag so the text handler knows we're collecting examples
    context.user_data["voice_learning_mode"] = True
    context.user_data.setdefault("voice_examples_pending", [])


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
    application.add_handler(CommandHandler("autopost", autopost_command))
    application.add_handler(CommandHandler("analytics", analytics_command))
    application.add_handler(CommandHandler("scheduled", scheduled_command))
    application.add_handler(CommandHandler("voice", voice_command))
    application.add_handler(CommandHandler("trends", trends_command))

    # 3. Callback queries (inline button presses — approval flow)
    application.add_handler(CallbackQueryHandler(handle_callback))

    # 4. Photo messages
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    # 5. Video messages (videos, video notes, GIFs/animations)
    application.add_handler(MessageHandler(
        filters.VIDEO | filters.VIDEO_NOTE | filters.ANIMATION, handle_video
    ))

    # 6. Text messages (catch-all for non-onboarding text)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))

    # Start polling
    logger.info("Dracarys Telegram bot starting...")
    await application.initialize()
    await application.start()
    await application.updater.start_polling(drop_pending_updates=True)

    # Wire Telegram bot into the scheduler for proactive messaging
    chat_id_str = await dracarys_app.store.get_preference("telegram_chat_id")
    if chat_id_str:
        dracarys_app.scheduler.wire(
            dracarys_app, bot=application.bot, chat_id=int(chat_id_str)
        )

    # Wire WhatsApp into scheduler if configured (gateway registered via health.py)
    from dracarys.utils.health import _whatsapp_gateway
    if _whatsapp_gateway:
        wa_phone = await dracarys_app.store.get_preference("whatsapp_phone")
        if wa_phone:
            dracarys_app.scheduler.wire(
                dracarys_app, whatsapp_gateway=_whatsapp_gateway, whatsapp_phone=wa_phone
            )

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
