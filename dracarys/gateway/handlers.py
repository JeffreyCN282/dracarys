"""Message type handlers for the Telegram gateway."""

import logging
import os
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from dracarys.app import Dracarys
from dracarys.gateway.keyboards import approval_keyboard, APPROVE_PREFIX, EDIT_PREFIX, CANCEL_PREFIX

logger = logging.getLogger(__name__)

MEDIA_DIR = "data/media"


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming text messages."""
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id
    text = update.message.text

    # Check for "go" approval shortcut
    pending_drafts = context.user_data.get("pending_drafts")
    if pending_drafts and text.lower().strip() in ("go", "yes", "post", "send", "do it"):
        await _publish_drafts(update, context, pending_drafts)
        return

    result = await app.handle_message(user_id, text)

    if result["type"] == "drafts":
        # Store drafts for approval flow
        context.user_data["pending_drafts"] = result.get("drafts", {})
        await update.message.reply_text(
            result["content"],
            reply_markup=approval_keyboard(),
        )
    elif result["type"] == "error":
        await update.message.reply_text(f"Error: {result['content']}")
    else:
        await update.message.reply_text(result["content"])


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming photo messages."""
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id
    caption = update.message.caption or "Create posts for this photo"

    # Download the photo
    photo = update.message.photo[-1]  # Highest resolution
    file = await context.bot.get_file(photo.file_id)

    Path(MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    local_path = os.path.join(MEDIA_DIR, f"{photo.file_unique_id}.jpg")
    await file.download_to_drive(local_path)

    # Save to media library
    await app.store.save_media(local_path, "image", description=caption)

    result = await app.handle_message(user_id, caption, images=[local_path])

    if result["type"] == "drafts":
        context.user_data["pending_drafts"] = result.get("drafts", {})
        context.user_data["pending_media"] = local_path
        await update.message.reply_text(
            result["content"],
            reply_markup=approval_keyboard(),
        )
    else:
        await update.message.reply_text(result["content"])


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline keyboard button presses."""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith(APPROVE_PREFIX):
        pending_drafts = context.user_data.get("pending_drafts")
        if pending_drafts:
            await _publish_drafts(update, context, pending_drafts)
        else:
            await query.edit_message_text("No pending drafts to publish.")

    elif data.startswith(EDIT_PREFIX):
        await query.edit_message_text(
            query.message.text + "\n\nTell me what to change and I'll regenerate."
        )

    elif data.startswith(CANCEL_PREFIX):
        context.user_data.pop("pending_drafts", None)
        context.user_data.pop("pending_media", None)
        await query.edit_message_text("Cancelled. The drafts have been discarded.")


async def _publish_drafts(update: Update, context: ContextTypes.DEFAULT_TYPE, drafts: dict):
    """Publish approved drafts to all platforms."""
    app: Dracarys = context.bot_data["app"]
    media_path = context.user_data.get("pending_media")

    # Save posts to database with 'posted' status
    # (actual platform posting is Week 2)
    posted_platforms = []
    for platform, content in drafts.items():
        if platform == "raw":
            continue
        post_id = await app.store.save_post(
            platform=platform,
            content=content,
            media_path=media_path,
            status="posted",
        )
        posted_platforms.append(platform)

    # Clear pending state
    context.user_data.pop("pending_drafts", None)
    context.user_data.pop("pending_media", None)

    if posted_platforms:
        platforms_str = ", ".join(posted_platforms)
        reply = f"Done. Content saved for: {platforms_str}.\n(Platform publishing coming in Week 2 — posts are stored and ready.)"
    else:
        reply = "No platforms to post to."

    if update.callback_query:
        await update.callback_query.edit_message_text(reply)
    else:
        await update.message.reply_text(reply)
