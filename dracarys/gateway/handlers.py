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
    """Publish approved drafts to all connected platforms."""
    app: Dracarys = context.bot_data["app"]
    media_path = context.user_data.get("pending_media")

    # Show a "posting..." message
    if update.callback_query:
        await update.callback_query.edit_message_text("Posting to your platforms...")
    else:
        status_msg = await update.message.reply_text("Posting to your platforms...")

    # Publish through real adapters
    results = await app.publish_to_platforms(drafts, media_path)

    # Clear pending state
    context.user_data.pop("pending_drafts", None)
    context.user_data.pop("pending_media", None)

    # Build result message
    lines = []
    posted = []
    saved = []
    failed = []

    for platform, result in results.items():
        status = result.get("status", "unknown")
        if status == "posted":
            posted.append(platform)
        elif status == "draft":
            saved.append(platform)
        else:
            failed.append(platform)

    if posted:
        lines.append(f"Posted to: {', '.join(posted)}")
    if saved:
        lines.append(f"Saved as draft (not connected): {', '.join(saved)}")
    if failed:
        lines.append(f"Failed: {', '.join(failed)}")

    if not results:
        # No adapters at all — just save to DB
        for platform, content in drafts.items():
            if platform == "raw":
                continue
            await app.store.save_post(
                platform=platform, content=content,
                media_path=media_path, status="draft",
            )
        lines.append("Drafts saved. Connect your platforms to start posting (/start).")

    reply = "Done. " + " | ".join(lines) if lines else "Done."

    if update.callback_query:
        try:
            await update.callback_query.edit_message_text(reply)
        except Exception:
            await context.bot.send_message(update.effective_chat.id, reply)
    else:
        await update.message.reply_text(reply)
