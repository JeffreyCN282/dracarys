"""Guided onboarding conversation flow via Telegram."""

import logging
from enum import Enum

from telegram import Update
from telegram.ext import (
    CommandHandler,
    ConversationHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from dracarys.app import Dracarys
from dracarys.brain.prompts import ONBOARDING_GREETING

logger = logging.getLogger(__name__)


class OnboardingState(int, Enum):
    GREETING = 0
    BRAND_NAME = 1
    BRAND_DESCRIPTION = 2
    VOICE_EXAMPLES = 3
    READY = 4


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /start command — begin onboarding."""
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id

    # Auto-authorize first user
    await app.auth.auto_authorize_first_user(user_id)

    # Check if already onboarded
    brand = await app.brand_manager.get_profile()
    if brand:
        await update.message.reply_text(
            f"Welcome back! I remember you — {brand['name']}. "
            "Send me a photo, tell me what's happening, or just say \"post something\" "
            "and I'll make it happen."
        )
        return ConversationHandler.END

    await update.message.reply_text(ONBOARDING_GREETING)
    return OnboardingState.BRAND_NAME


async def receive_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receive the user's name."""
    name = update.message.text.strip()
    context.user_data["user_name"] = name

    await update.message.reply_text(
        f"Good to meet you, {name}. What's your business or brand about? "
        "Just tell me in your own words — I'll figure out the voice from there."
    )
    return OnboardingState.BRAND_DESCRIPTION


async def receive_brand_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receive the brand description."""
    app: Dracarys = context.bot_data["app"]
    description = update.message.text.strip()
    name = context.user_data.get("user_name", "your brand")

    # Save brand profile
    await app.brand_manager.setup_brand(name, description)

    await update.message.reply_text(
        "Got it. Now, if you have any example posts you've done before that you liked, "
        "send them to me (just paste the text). This helps me learn your voice.\n\n"
        "Send as many as you want, then say \"done\" when you're finished. "
        "Or say \"skip\" to skip this step."
    )
    context.user_data["voice_examples"] = []
    return OnboardingState.VOICE_EXAMPLES


async def receive_voice_example(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Collect voice examples."""
    app: Dracarys = context.bot_data["app"]
    text = update.message.text.strip().lower()

    if text in ("done", "skip", "finish"):
        examples = context.user_data.get("voice_examples", [])
        if examples:
            voice_attrs = await app.voice_manager.learn_from_examples(examples)
            tone = voice_attrs.get("tone", "your unique style")
            await update.message.reply_text(
                f"I've learned your voice — {tone}. "
                "I'm ready. Send me a photo, tell me what's happening, "
                "or just say \"post something\" and I'll make it happen."
            )
        else:
            await update.message.reply_text(
                "No worries — I'll learn your voice as we go. "
                "I'm ready. Send me a photo, tell me what's happening, "
                "or just say \"post something\" and I'll make it happen."
            )
        return ConversationHandler.END

    # Store the example
    context.user_data["voice_examples"].append(update.message.text)
    count = len(context.user_data["voice_examples"])
    await update.message.reply_text(
        f"Got it ({count} example{'s' if count > 1 else ''}). "
        "Send more, or say \"done\" when you're finished."
    )
    return OnboardingState.VOICE_EXAMPLES


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel onboarding."""
    await update.message.reply_text(
        "Onboarding cancelled. Send /start whenever you're ready to try again."
    )
    return ConversationHandler.END


def get_onboarding_handler() -> ConversationHandler:
    """Build the onboarding ConversationHandler."""
    return ConversationHandler(
        entry_points=[CommandHandler("start", start_command)],
        states={
            OnboardingState.BRAND_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_name),
            ],
            OnboardingState.BRAND_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_brand_description),
            ],
            OnboardingState.VOICE_EXAMPLES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_voice_example),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
