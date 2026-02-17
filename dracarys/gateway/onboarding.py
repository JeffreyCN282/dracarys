"""Guided onboarding conversation flow via Telegram.

State machine:
START -> GREETING -> BRAND_NAME -> BRAND_DESCRIPTION ->
PLATFORM_X -> PLATFORM_LINKEDIN -> PLATFORM_INSTAGRAM -> PLATFORM_TIKTOK ->
VOICE_EXAMPLES -> READY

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
    READY = 11


def _connect_skip_keyboard(platform: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Connect", callback_data=f"onboard:connect:{platform}"),
            InlineKeyboardButton("Skip", callback_data=f"onboard:skip:{platform}"),
        ]
    ])


# ---- Entry Point ----

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /start — begin onboarding or welcome back."""
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id

    await app.auth.auto_authorize_first_user(user_id)

    brand = await app.brand_manager.get_profile()
    if brand:
        await update.message.reply_text(
            f"Welcome back! I remember you — {brand['name']}. "
            "Send me a photo, tell me what's happening, or just say \"post something\"."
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
        "Now let's connect your social accounts. We'll start with X (Twitter).\n\n"
        "You'll need a developer account with X to connect. If you don't have one, "
        "you can skip and come back later.",
        reply_markup=_connect_skip_keyboard("x"),
    )
    return OnboardingState.PLATFORM_X


# ---- X (Twitter) ----

async def platform_x_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data  # "onboard:connect:x" or "onboard:skip:x"

    if "skip" in action:
        await query.edit_message_text(
            "Skipped X. No problem — you can connect it later with /connect.\n\n"
            "Next up: LinkedIn.",
            reply_markup=_connect_skip_keyboard("linkedin"),
        )
        return OnboardingState.PLATFORM_LINKEDIN

    # Connect X
    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    if not app.platform_adapters.get("x"):
        await query.edit_message_text(
            "X adapter is not configured (missing client ID/secret in config). "
            "Skipping for now.\n\nNext up: LinkedIn.",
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

    # Wait for OAuth callback in the background
    asyncio.create_task(_wait_for_platform_auth(
        update, context, "x", state, OnboardingState.PLATFORM_LINKEDIN
    ))
    return OnboardingState.PLATFORM_X_WAIT


async def platform_x_wait(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """While waiting for OAuth, any text message just reminds the user."""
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
        await query.edit_message_text(
            "Skipped TikTok. No worries — you can always connect it later.\n\n"
            "Now, if you have any example posts you've done before that you liked, "
            "send them to me (paste the text). This helps me learn your voice.\n\n"
            "Send as many as you want, then say \"done\". Or say \"skip\" to skip."
        )
        context.user_data["voice_examples"] = []
        return OnboardingState.VOICE_EXAMPLES

    from dracarys.app import Dracarys
    app: Dracarys = context.bot_data["app"]

    if not app.platform_adapters.get("tiktok"):
        await query.edit_message_text(
            "TikTok adapter is not configured. Skipping.\n\n"
            "Now let's learn your voice. Send me example posts you've liked, "
            "then say \"done\". Or say \"skip\"."
        )
        context.user_data["voice_examples"] = []
        return OnboardingState.VOICE_EXAMPLES

    adapter = app.platform_adapters["tiktok"]
    auth_url, state = adapter.get_auth_url(app.oauth_manager)
    context.user_data["oauth_state_tiktok"] = state

    await query.edit_message_text(
        f"Tap this link to authorize TikTok:\n\n{auth_url}\n\n"
        "Waiting for you..."
    )

    asyncio.create_task(_wait_for_platform_auth(
        update, context, "tiktok", state, None  # Last platform, goes to voice
    ))
    return OnboardingState.PLATFORM_TIKTOK_WAIT


async def platform_tiktok_wait(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Still waiting for TikTok authorization. Tap the link above, or say /skip."
    )
    return OnboardingState.PLATFORM_TIKTOK_WAIT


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
            await update.message.reply_text(
                f"I've learned your voice — {tone}.\n\n"
                "I'm ready. Send me a photo, tell me what's happening, "
                "or just say \"post something\" and I'll make it happen."
            )
        else:
            await update.message.reply_text(
                "No worries — I'll learn your voice as we go.\n\n"
                "I'm ready. Send me a photo, tell me what's happening, "
                "or just say \"post something\" and I'll make it happen."
            )
        return ConversationHandler.END

    context.user_data.setdefault("voice_examples", []).append(update.message.text)
    count = len(context.user_data["voice_examples"])
    await update.message.reply_text(
        f"Got it ({count} example{'s' if count > 1 else ''}). "
        "Send more, or say \"done\" when you're finished."
    )
    return OnboardingState.VOICE_EXAMPLES


# ---- Skip command (works in any platform wait state) ----

async def skip_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /skip during platform connection — move to next platform."""
    # Determine which state we're in and advance accordingly
    # The ConversationHandler tracks the state, so we just send the next prompt
    await update.message.reply_text(
        "Skipped. Moving on.\n\n"
        "If you have any example posts you've liked, send them now. "
        "Or say \"done\" to finish setup.",
    )
    context.user_data.setdefault("voice_examples", [])
    return OnboardingState.VOICE_EXAMPLES


# ---- Cancel ----

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Onboarding cancelled. Send /start whenever you're ready."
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
    """Background task: wait for OAuth callback, exchange code, store credentials.

    This runs as an asyncio task so the conversation isn't blocked.
    When the callback arrives, it sends a confirmation message to the user.
    """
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

    # Exchange the auth code for tokens
    try:
        adapter = app.platform_adapters[platform]
        code = result["code"]
        redirect_uri = app.oauth_manager.get_callback_url(platform)

        if platform == "x":
            tokens = await adapter.exchange_code(code, result.get("code_verifier", ""), redirect_uri)
        elif platform == "linkedin":
            tokens = await adapter.exchange_code(code, redirect_uri)
        elif platform == "instagram":
            tokens = await adapter.exchange_code(code, redirect_uri)
        elif platform == "tiktok":
            tokens = await adapter.exchange_code(code, redirect_uri)
        else:
            tokens = {}

        # Encrypt and store credentials
        creds_json = json.dumps(tokens)
        encrypted = app.credentials.encrypt(creds_json)
        await app.store.save_platform(platform, encrypted)

        platform_labels = {"x": "X (Twitter)", "linkedin": "LinkedIn", "instagram": "Instagram", "tiktok": "TikTok"}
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
    """Build the full onboarding ConversationHandler with platform connections."""
    # Callback query patterns for each platform
    x_pattern = r"^onboard:(connect|skip):x$"
    linkedin_pattern = r"^onboard:(connect|skip):linkedin$"
    instagram_pattern = r"^onboard:(connect|skip):instagram$"
    tiktok_pattern = r"^onboard:(connect|skip):tiktok$"

    text_not_command = MessageHandler(filters.TEXT & ~filters.COMMAND, None)

    return ConversationHandler(
        entry_points=[CommandHandler("start", start_command)],
        states={
            OnboardingState.BRAND_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_name),
            ],
            OnboardingState.BRAND_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_brand_description),
            ],
            # Platform connection states
            OnboardingState.PLATFORM_X: [
                CallbackQueryHandler(platform_x_callback, pattern=x_pattern),
            ],
            OnboardingState.PLATFORM_X_WAIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, platform_x_wait),
                CommandHandler("skip", skip_command),
                # Also handle the LinkedIn connect/skip if OAuth completes and message arrives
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
            # Voice learning
            OnboardingState.VOICE_EXAMPLES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_voice_example),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("skip", skip_command),
        ],
    )
