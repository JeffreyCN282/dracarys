"""Guided onboarding conversation flow via Telegram.

State machine:
START -> GREETING -> BRAND_NAME -> BRAND_DESCRIPTION ->
PLATFORM_X -> PLATFORM_LINKEDIN -> PLATFORM_INSTAGRAM -> PLATFORM_TIKTOK ->
VOICE_EXAMPLES -> PREFERENCES_APPROVAL -> PREFERENCES_TIMES -> READY

Each platform step sends an OAuth link and waits for the callback,
or the user can skip with an inline button.
"""

import asyncio
import json
import logging
from enum import Enum

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from dracarys.brain.prompts import ONBOARDING_GREETING

logger = logging.getLogger(__name__)


class OnboardingState(int, Enum):
    BRAND_NAME = 0
    BRAND_DESCRIPTION = 1
    PLATFORM_X = 2
    PLATFORM_X_WAIT = 3
    PLATFORM_LINKEDIN = 4
    PLATFORM_LINKEDIN_WAIT = 5
    PLATFORM_INSTAGRAM = 6
    PLATFORM_INSTAGRAM_WAIT = 7
    PLATFORM_TIKTOK = 8
    PLATFORM_TIKTOK_WAIT = 9
    VOICE_EXAMPLES = 10
    PREFERENCES_APPROVAL = 11
    PREFERENCES_TIMES = 12
    READY = 13


def _connect_skip_keyboard(platform: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Connect", callback_data=f"onboard:connect:{platform}"),
            InlineKeyboardButton("Skip", callback_data=f"onboard:skip:{platform}"),
        ]
    ])


def _approval_mode_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Always ask first", callback_data="onboard:approval:always")],
        [InlineKeyboardButton("Auto-post (no approval)", callback_data="onboard:approval:auto")],
        [InlineKeyboardButton("Smart (ask for first week, then auto)", callback_data="onboard:approval:smart")],
    ])


# ---- Entry Point ----

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /start — begin onboarding or welcome back."""
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id

    await app.auth.auto_authorize_first_user(user_id)

    # Store chat ID for proactive messaging (scheduler, summaries)
    chat_id = update.effective_chat.id
    await app.store.set_preference("telegram_chat_id", str(chat_id))

    brand = await app.brand_manager.get_profile()
    if brand:
        await update.message.reply_text(
            f"Welcome back! I remember you — {brand['name']}. "
            "Send me a photo, tell me what's happening, or just say \"post something\".\n\n"
            "Commands: /status /autopost /analytics /scheduled"
        )
        return ConversationHandler.END

    await update.message.reply_text(ONBOARDING_GREETING)
    return OnboardingState.BRAND_NAME


# ---- Brand Setup ----

async def receive_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = update.message.text.strip()
    context.user_data["user_name"] = name
    await update.message.reply_text(
        f"Good to meet you, {name}. What's your business or brand about? "
        "Just tell me in your own words — I'll figure out the voice from there."
    )
    return OnboardingState.BRAND_DESCRIPTION


async def receive_brand_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]
    description = update.message.text.strip()
    name = context.user_data.get("user_name", "your brand")

    await app.brand_manager.setup_brand(name, description)

    await update.message.reply_text(
        "Love it. I already have ideas.\n\n"
        "Now let's connect your social accounts. We'll start with X (Twitter).\n\n"
        "You'll need a developer account with X to connect. If you don't have one, "
        "no worries — skip and come back later.",
        reply_markup=_connect_skip_keyboard("x"),
    )
    return OnboardingState.PLATFORM_X


# ---- X (Twitter) ----

async def platform_x_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data

    if "skip" in action:
        await query.edit_message_text(
            "Skipped X. No problem — you can connect it later with /connect.\n\n"
            "Next up: LinkedIn.",
            reply_markup=_connect_skip_keyboard("linkedin"),
        )
        return OnboardingState.PLATFORM_LINKEDIN

    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    if not app.platform_adapters.get("x"):
        await query.edit_message_text(
            "X adapter is not configured (missing client ID/secret). "
            "Skipping for now — you can set it up later.\n\nNext up: LinkedIn.",
            reply_markup=_connect_skip_keyboard("linkedin"),
        )
        return OnboardingState.PLATFORM_LINKEDIN

    adapter = app.platform_adapters["x"]
    auth_url, state = adapter.get_auth_url(app.oauth_manager)
    context.user_data["oauth_state_x"] = state

    await query.edit_message_text(
        f"Tap this link to authorize X (Twitter):\n\n{auth_url}\n\n"
        "Once you approve in the browser, I'll confirm the connection here. "
        "Waiting for you..."
    )

    asyncio.create_task(_wait_for_platform_auth(
        update, context, "x", state, OnboardingState.PLATFORM_LINKEDIN
    ))
    return OnboardingState.PLATFORM_X_WAIT


async def platform_x_wait(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Still waiting for you to authorize X in your browser. "
        "Tap the link above, or say /skip to skip this platform."
    )
    return OnboardingState.PLATFORM_X_WAIT


# ---- LinkedIn ----

async def platform_linkedin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data

    if "skip" in action:
        await query.edit_message_text(
            "Skipped LinkedIn.\n\nNext up: Instagram. This one is a bit more involved — "
            "it requires a Facebook Page linked to an Instagram Business account.",
            reply_markup=_connect_skip_keyboard("instagram"),
        )
        return OnboardingState.PLATFORM_INSTAGRAM

    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    if not app.platform_adapters.get("linkedin"):
        await query.edit_message_text(
            "LinkedIn adapter is not configured. Skipping.\n\nNext: Instagram.",
            reply_markup=_connect_skip_keyboard("instagram"),
        )
        return OnboardingState.PLATFORM_INSTAGRAM

    adapter = app.platform_adapters["linkedin"]
    auth_url, state = adapter.get_auth_url(app.oauth_manager)
    context.user_data["oauth_state_linkedin"] = state

    await query.edit_message_text(
        f"Tap this link to authorize LinkedIn:\n\n{auth_url}\n\n"
        "Waiting for you to approve..."
    )

    asyncio.create_task(_wait_for_platform_auth(
        update, context, "linkedin", state, OnboardingState.PLATFORM_INSTAGRAM
    ))
    return OnboardingState.PLATFORM_LINKEDIN_WAIT


async def platform_linkedin_wait(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Still waiting for LinkedIn authorization. Tap the link above, or say /skip."
    )
    return OnboardingState.PLATFORM_LINKEDIN_WAIT


# ---- Instagram ----

async def platform_instagram_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data

    if "skip" in action:
        await query.edit_message_text(
            "Skipped Instagram.\n\nLast one: TikTok. This requires a TikTok developer "
            "app which can take days to approve — feel free to skip.",
            reply_markup=_connect_skip_keyboard("tiktok"),
        )
        return OnboardingState.PLATFORM_TIKTOK

    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    if not app.platform_adapters.get("instagram"):
        await query.edit_message_text(
            "Instagram adapter is not configured. Skipping.\n\nLast: TikTok.",
            reply_markup=_connect_skip_keyboard("tiktok"),
        )
        return OnboardingState.PLATFORM_TIKTOK

    adapter = app.platform_adapters["instagram"]
    auth_url, state = adapter.get_auth_url(app.oauth_manager)
    context.user_data["oauth_state_instagram"] = state

    await query.edit_message_text(
        f"Tap this link to authorize Instagram (via Facebook):\n\n{auth_url}\n\n"
        "Make sure you have a Facebook Page linked to your Instagram Business account. "
        "Waiting for you..."
    )

    asyncio.create_task(_wait_for_platform_auth(
        update, context, "instagram", state, OnboardingState.PLATFORM_TIKTOK
    ))
    return OnboardingState.PLATFORM_INSTAGRAM_WAIT


async def platform_instagram_wait(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Still waiting for Instagram authorization. Tap the link above, or say /skip."
    )
    return OnboardingState.PLATFORM_INSTAGRAM_WAIT


# ---- TikTok ----

async def platform_tiktok_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data

    if "skip" in action:
        return await _transition_to_voice(query, context)

    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    if not app.platform_adapters.get("tiktok"):
        await query.edit_message_text(
            "TikTok adapter is not configured. Skipping."
        )
        return await _transition_to_voice(query, context, already_edited=True)

    adapter = app.platform_adapters["tiktok"]
    auth_url, state = adapter.get_auth_url(app.oauth_manager)
    context.user_data["oauth_state_tiktok"] = state

    await query.edit_message_text(
        f"Tap this link to authorize TikTok:\n\n{auth_url}\n\n"
        "Waiting for you..."
    )

    asyncio.create_task(_wait_for_platform_auth(
        update, context, "tiktok", state, None
    ))
    return OnboardingState.PLATFORM_TIKTOK_WAIT


async def platform_tiktok_wait(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Still waiting for TikTok authorization. Tap the link above, or say /skip."
    )
    return OnboardingState.PLATFORM_TIKTOK_WAIT


async def _transition_to_voice(query, context, already_edited=False):
    """Shared transition from TikTok (skip or not configured) to voice examples."""
    msg = (
        "Now, send me some example posts you've done before that you liked "
        "(just paste the text). This helps me learn your voice.\n\n"
        "Send as many as you want, then say \"done\". Or say \"skip\" to skip."
    )
    context.user_data["voice_examples"] = []
    if already_edited:
        await query.message.reply_text(msg)
    else:
        await query.edit_message_text(
            "Skipped TikTok. No worries — you can always connect it later.\n\n" + msg
        )
    return OnboardingState.VOICE_EXAMPLES


# ---- Voice Learning ----

async def receive_voice_example(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]
    text = update.message.text.strip().lower()

    if text in ("done", "skip", "finish"):
        examples = context.user_data.get("voice_examples", [])
        if examples:
            voice_attrs = await app.voice_manager.learn_from_examples(examples)
            tone = voice_attrs.get("tone", "your unique style")
            style = voice_attrs.get("style", "")
            style_note = f" ({style})" if style else ""
            await update.message.reply_text(
                f"Got it — I can see your style: {tone}{style_note}.\n"
                f"I've stored {len(examples)} example{'s' if len(examples) > 1 else ''} "
                "and I'll keep learning as you approve posts.\n\n"
                "One more thing before we're done."
            )
        else:
            await update.message.reply_text(
                "No worries — I'll learn your voice as you approve posts. "
                "You can also send me examples anytime with /voice.\n\n"
                "One more thing before we're done."
            )

        # Transition to preferences
        await update.message.reply_text(
            "How do you want me to handle posting?\n\n"
            "\"Always ask\" = I'll show you previews and wait for approval.\n"
            "\"Auto-post\" = I post without asking (you can review later).\n"
            "\"Smart\" = I ask for the first week, then go auto once I learn your taste.",
            reply_markup=_approval_mode_keyboard(),
        )
        return OnboardingState.PREFERENCES_APPROVAL

    context.user_data.setdefault("voice_examples", []).append(update.message.text)
    count = len(context.user_data["voice_examples"])
    await update.message.reply_text(
        f"Got it ({count} example{'s' if count > 1 else ''}). "
        "Send more, or say \"done\" when you're finished."
    )
    return OnboardingState.VOICE_EXAMPLES


# ---- Preferences ----

async def preferences_approval_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle approval mode selection."""
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]
    query = update.callback_query
    await query.answer()

    mode = query.data.split(":")[-1]  # "always", "auto", or "smart"
    await app.store.set_preference("approval_mode", mode)

    mode_labels = {
        "always": "Always ask before posting",
        "auto": "Auto-post without asking",
        "smart": "Smart mode (ask first week, then auto)",
    }
    label = mode_labels.get(mode, mode)

    await query.edit_message_text(
        f"Set to: {label}.\n\n"
        "Last question — what times work best for posting? "
        "Send me up to 3 times in 24h format, separated by commas.\n\n"
        "Example: 10:00, 14:00, 18:00\n\n"
        "Or say \"default\" to use 10am, 2pm, 6pm."
    )
    return OnboardingState.PREFERENCES_TIMES


async def preferences_times(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle posting times preference."""
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]
    text = update.message.text.strip().lower()

    if text == "default":
        times = ["10:00", "14:00", "18:00"]
    else:
        # Parse comma-separated times
        parts = [t.strip() for t in text.replace(";", ",").split(",")]
        times = []
        for part in parts:
            # Accept formats: "10:00", "10", "10am", "2pm"
            part = part.strip()
            if not part:
                continue
            if "am" in part or "pm" in part:
                is_pm = "pm" in part
                num = part.replace("am", "").replace("pm", "").strip().split(":")[0]
                hour = int(num)
                if is_pm and hour < 12:
                    hour += 12
                if not is_pm and hour == 12:
                    hour = 0
                times.append(f"{hour:02d}:00")
            elif ":" in part:
                times.append(part)
            else:
                try:
                    hour = int(part)
                    times.append(f"{hour:02d}:00")
                except ValueError:
                    pass

        if not times:
            times = ["10:00", "14:00", "18:00"]

    await app.store.set_preference("posting_times", json.dumps(times))

    times_display = ", ".join(times)

    # Final ready message
    connected = await app.get_connected_platforms()
    platform_labels = {
        "x": "X (Twitter)", "linkedin": "LinkedIn",
        "instagram": "Instagram", "tiktok": "TikTok",
    }

    lines = [f"Posting times set to: {times_display}\n"]

    if connected:
        connected_names = [platform_labels.get(p, p) for p in connected]
        lines.append(f"Connected platforms: {', '.join(connected_names)}")
    else:
        lines.append("No platforms connected yet — use /start to connect them anytime.")

    lines.append(
        "\nSetup complete! Here's what you can do:\n"
        "- Send me a photo or text to create posts\n"
        "- Say \"generate an image of...\" for AI images\n"
        "- Say \"schedule this for tomorrow at 10am\"\n"
        "- Say \"handle everything\" for auto-post mode\n"
        "- /analytics for performance insights\n"
        "- /autopost to toggle auto-post\n"
        "- /voice to teach me your writing style\n"
        "- /status to check connections\n\n"
        "I'm ready. Send me something and let's make it happen."
    )

    await update.message.reply_text("\n".join(lines))
    return ConversationHandler.END


# ---- Skip command (works in any platform wait state) ----

async def skip_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /skip during platform connection — move to voice examples."""
    await update.message.reply_text(
        "Skipped. Moving on.\n\n"
        "Send me example posts you've liked to help me learn your voice. "
        "Or say \"done\" to skip this step.",
    )
    context.user_data.setdefault("voice_examples", [])
    return OnboardingState.VOICE_EXAMPLES


# ---- Cancel ----

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Onboarding cancelled. Send /start whenever you're ready to try again."
    )
    return ConversationHandler.END


# ---- OAuth Completion Helper ----

async def _wait_for_platform_auth(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    platform: str,
    state: str,
    next_state_hint,
):
    """Background task: wait for OAuth callback, exchange code, store credentials."""
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    result = await app.oauth_manager.wait_for_auth(state)

    chat_id = update.effective_chat.id
    bot = context.bot

    if not result or "error" in result:
        error_msg = result.get("error", "Timed out") if result else "Timed out"
        await bot.send_message(
            chat_id,
            f"Failed to connect {platform}: {error_msg}. "
            "You can try again later with /connect.",
        )
        return

    try:
        adapter = app.platform_adapters[platform]
        code = result["code"]
        redirect_uri = app.oauth_manager.get_callback_url(platform)

        if platform == "x":
            tokens = await adapter.exchange_code(code, result.get("code_verifier", ""), redirect_uri)
        else:
            tokens = await adapter.exchange_code(code, redirect_uri)

        creds_json = json.dumps(tokens)
        encrypted = app.credentials.encrypt(creds_json)
        await app.store.save_platform(platform, encrypted)

        # Reload credentials into the adapter so it's immediately usable
        await adapter.authenticate(tokens)

        platform_labels = {
            "x": "X (Twitter)", "linkedin": "LinkedIn",
            "instagram": "Instagram", "tiktok": "TikTok",
        }
        label = platform_labels.get(platform, platform)
        await bot.send_message(chat_id, f"{label} is connected!")
        logger.info("Platform %s connected successfully", platform)

    except Exception as e:
        logger.exception("Failed to exchange OAuth code for %s", platform)
        await bot.send_message(
            chat_id,
            f"Connected to {platform} but couldn't complete token exchange: {e}. "
            "You can try again later.",
        )


# ---- Build ConversationHandler ----

def get_onboarding_handler() -> ConversationHandler:
    """Build the full onboarding ConversationHandler."""
    x_pattern = r"^onboard:(connect|skip):x$"
    linkedin_pattern = r"^onboard:(connect|skip):linkedin$"
    instagram_pattern = r"^onboard:(connect|skip):instagram$"
    tiktok_pattern = r"^onboard:(connect|skip):tiktok$"
    approval_pattern = r"^onboard:approval:(always|auto|smart)$"

    return ConversationHandler(
        entry_points=[CommandHandler("start", start_command)],
        states={
            OnboardingState.BRAND_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_name),
            ],
            OnboardingState.BRAND_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_brand_description),
            ],
            OnboardingState.PLATFORM_X: [
                CallbackQueryHandler(platform_x_callback, pattern=x_pattern),
            ],
            OnboardingState.PLATFORM_X_WAIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, platform_x_wait),
                CommandHandler("skip", skip_command),
                CallbackQueryHandler(platform_linkedin_callback, pattern=linkedin_pattern),
            ],
            OnboardingState.PLATFORM_LINKEDIN: [
                CallbackQueryHandler(platform_linkedin_callback, pattern=linkedin_pattern),
            ],
            OnboardingState.PLATFORM_LINKEDIN_WAIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, platform_linkedin_wait),
                CommandHandler("skip", skip_command),
                CallbackQueryHandler(platform_instagram_callback, pattern=instagram_pattern),
            ],
            OnboardingState.PLATFORM_INSTAGRAM: [
                CallbackQueryHandler(platform_instagram_callback, pattern=instagram_pattern),
            ],
            OnboardingState.PLATFORM_INSTAGRAM_WAIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, platform_instagram_wait),
                CommandHandler("skip", skip_command),
                CallbackQueryHandler(platform_tiktok_callback, pattern=tiktok_pattern),
            ],
            OnboardingState.PLATFORM_TIKTOK: [
                CallbackQueryHandler(platform_tiktok_callback, pattern=tiktok_pattern),
            ],
            OnboardingState.PLATFORM_TIKTOK_WAIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, platform_tiktok_wait),
                CommandHandler("skip", skip_command),
            ],
            OnboardingState.VOICE_EXAMPLES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_voice_example),
            ],
            OnboardingState.PREFERENCES_APPROVAL: [
                CallbackQueryHandler(preferences_approval_callback, pattern=approval_pattern),
            ],
            OnboardingState.PREFERENCES_TIMES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, preferences_times),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("skip", skip_command),
        ],
    )
