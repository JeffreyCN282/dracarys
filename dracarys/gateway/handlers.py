"""Message type handlers for the Telegram gateway."""

import logging
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from dracarys.app import Dracarys
from dracarys.gateway.keyboards import approval_keyboard, APPROVE_PREFIX, EDIT_PREFIX, CANCEL_PREFIX

logger = logging.getLogger(__name__)

MEDIA_DIR = "data/media"


def _parse_schedule_time(text: str) -> datetime | None:
    """Extract a scheduling time from user text. Returns UTC datetime or None."""
    lower = text.lower()
    now = datetime.utcnow()

    # "tomorrow at 10am" / "tomorrow at 2pm" / "tomorrow 10:00"
    m = re.search(r'tomorrow\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', lower)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2)) if m.group(2) else 0
        if m.group(3) == "pm" and hour < 12:
            hour += 12
        if m.group(3) == "am" and hour == 12:
            hour = 0
        tomorrow = now.date() + timedelta(days=1)
        return datetime.combine(tomorrow, datetime.min.time().replace(hour=hour, minute=minute))

    # "in N hours"
    m = re.search(r'in\s+(\d+)\s+hours?', lower)
    if m:
        return now + timedelta(hours=int(m.group(1)))

    # "at 10am" / "at 14:00" (today or tomorrow if past)
    m = re.search(r'(?:at|for)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', lower)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2)) if m.group(2) else 0
        if m.group(3) == "pm" and hour < 12:
            hour += 12
        if m.group(3) == "am" and hour == 12:
            hour = 0
        target = datetime.combine(now.date(), datetime.min.time().replace(hour=hour, minute=minute))
        if target <= now:
            target += timedelta(days=1)
        return target

    # "next week" — same day next week, 10am
    if "next week" in lower:
        return datetime.combine(now.date() + timedelta(weeks=1), datetime.min.time().replace(hour=10))

    return None


async def _ensure_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Store the chat ID and wire Telegram bot into scheduler for proactive messaging."""
    app: Dracarys = context.bot_data["app"]
    chat_id = update.effective_chat.id
    stored = await app.store.get_preference("telegram_chat_id")
    if not stored or int(stored) != chat_id:
        await app.store.set_preference("telegram_chat_id", str(chat_id))
        app.scheduler.wire(app, bot=context.bot, chat_id=chat_id)


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming text messages."""
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id
    text = update.message.text

    await _ensure_chat_id(update, context)

    # Handle plain-text "connect <platform>" (without slash)
    import re as _re
    _connect_match = _re.match(r'^connect\s+(\w+)$', text.strip(), _re.IGNORECASE)
    if _connect_match:
        from dracarys.gateway.bot import connect_command
        # Inject the platform as args so connect_command can parse it
        context.args = [_connect_match.group(1)]
        await connect_command(update, context)
        context.args = None
        return

    # Voice learning mode — collecting example posts after /voice
    if context.user_data.get("voice_learning_mode"):
        lower = text.strip().lower()
        if lower in ("done", "finish", "stop"):
            examples = context.user_data.pop("voice_examples_pending", [])
            context.user_data.pop("voice_learning_mode", None)
            if examples:
                await update.message.reply_text(f"Analyzing {len(examples)} example{'s' if len(examples) > 1 else ''}...")
                voice_attrs = await app.voice_manager.learn_from_examples(examples)
                tone = voice_attrs.get("tone", "your style")
                style = voice_attrs.get("style", "")
                style_note = f" ({style})" if style else ""
                await update.message.reply_text(
                    f"Voice updated: {tone}{style_note}.\n"
                    "I'll use this style for all future posts."
                )
            else:
                await update.message.reply_text("No examples received. Voice profile unchanged.")
            return
        elif lower == "cancel":
            context.user_data.pop("voice_examples_pending", None)
            context.user_data.pop("voice_learning_mode", None)
            await update.message.reply_text("Voice learning cancelled.")
            return
        else:
            context.user_data.setdefault("voice_examples_pending", []).append(text)
            count = len(context.user_data["voice_examples_pending"])
            await update.message.reply_text(
                f"Got it ({count} example{'s' if count > 1 else ''}). "
                "Send more, or say \"done\" to analyze."
            )
            return

    # Check for "go" approval shortcut
    pending_drafts = context.user_data.get("pending_drafts")
    pending_mode = context.user_data.get("pending_mode", "post")
    if pending_drafts and text.lower().strip() in ("go", "yes", "post", "send", "do it", "schedule"):
        if pending_mode == "schedule":
            await _schedule_drafts(update, context, pending_drafts)
        else:
            await _publish_drafts(update, context, pending_drafts)
        return

    result = await app.handle_message(user_id, text)

    if result["type"] == "drafts":
        context.user_data["pending_drafts"] = result.get("drafts", {})
        context.user_data["pending_mode"] = "post"
        # If an AI-generated image is attached, send it as a preview
        generated_image = result.get("generated_image")
        if generated_image and os.path.exists(generated_image):
            context.user_data["pending_media"] = generated_image
            with open(generated_image, "rb") as img:
                await update.message.reply_photo(photo=img, caption="Generated image:")
        await update.message.reply_text(
            result["content"],
            reply_markup=approval_keyboard(),
        )
    elif result["type"] == "schedule_drafts":
        context.user_data["pending_drafts"] = result.get("drafts", {})
        context.user_data["pending_mode"] = "schedule"
        context.user_data["schedule_original_message"] = result.get("original_message", "")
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

    await _ensure_chat_id(update, context)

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


async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming video messages (videos, video notes, animations)."""
    app: Dracarys = context.bot_data["app"]
    user_id = update.effective_user.id
    caption = update.message.caption or "Create posts for this video"

    await _ensure_chat_id(update, context)

    # Get the video file (could be video, video_note, or animation/GIF)
    video = update.message.video or update.message.video_note or update.message.animation
    if not video:
        await update.message.reply_text("Couldn't process that video. Try sending it again.")
        return

    file = await context.bot.get_file(video.file_id)

    Path(MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    ext = ".mp4"
    if update.message.animation:
        ext = ".gif"
    local_path = os.path.join(MEDIA_DIR, f"{video.file_unique_id}{ext}")
    await file.download_to_drive(local_path)

    # Save to media library
    file_type = "video"
    if update.message.animation:
        file_type = "animation"
    await app.store.save_media(local_path, file_type, description=caption)

    # For video, we can still generate text content — the video itself
    # gets attached as media when posting to platforms that support it.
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
        pending_mode = context.user_data.get("pending_mode", "post")
        if pending_drafts:
            if pending_mode == "schedule":
                await _schedule_drafts(update, context, pending_drafts)
            else:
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
        context.user_data.pop("pending_mode", None)
        context.user_data.pop("schedule_original_message", None)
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


async def _schedule_drafts(update: Update, context: ContextTypes.DEFAULT_TYPE, drafts: dict):
    """Schedule approved drafts for future publication."""
    app: Dracarys = context.bot_data["app"]
    media_path = context.user_data.get("pending_media")
    original_message = context.user_data.get("schedule_original_message", "")

    # Parse the scheduling time from the original message
    publish_at = _parse_schedule_time(original_message)
    if not publish_at:
        # Default: 1 hour from now
        publish_at = datetime.utcnow() + timedelta(hours=1)

    # Show scheduling message
    if update.callback_query:
        await update.callback_query.edit_message_text(
            f"Scheduling for {publish_at.strftime('%Y-%m-%d %H:%M')} UTC..."
        )
    else:
        await update.message.reply_text(
            f"Scheduling for {publish_at.strftime('%Y-%m-%d %H:%M')} UTC..."
        )

    scheduled_count = 0
    for platform, content in drafts.items():
        if platform == "raw":
            continue
        await app.scheduler.schedule_post(
            platform=platform,
            content=content,
            publish_at=publish_at,
            media_path=media_path,
        )
        scheduled_count += 1

    # Clear pending state
    context.user_data.pop("pending_drafts", None)
    context.user_data.pop("pending_media", None)
    context.user_data.pop("pending_mode", None)
    context.user_data.pop("schedule_original_message", None)

    reply = (
        f"Scheduled {scheduled_count} posts for "
        f"{publish_at.strftime('%Y-%m-%d %H:%M')} UTC. "
        f"Use /scheduled to see pending posts."
    )

    try:
        if update.callback_query:
            await update.callback_query.edit_message_text(reply)
        else:
            await update.message.reply_text(reply)
    except Exception:
        await context.bot.send_message(update.effective_chat.id, reply)
