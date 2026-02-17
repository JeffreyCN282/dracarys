"""Inline keyboard button layouts for Telegram."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

# Callback data prefixes
APPROVE_PREFIX = "approve:"
EDIT_PREFIX = "edit:"
CANCEL_PREFIX = "cancel:"
PLATFORM_PREFIX = "platform:"


def approval_keyboard(draft_id: str = "latest") -> InlineKeyboardMarkup:
    """Approve / Edit / Cancel buttons for content preview."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Go", callback_data=f"{APPROVE_PREFIX}{draft_id}"),
            InlineKeyboardButton("Edit", callback_data=f"{EDIT_PREFIX}{draft_id}"),
            InlineKeyboardButton("Cancel", callback_data=f"{CANCEL_PREFIX}{draft_id}"),
        ]
    ])


def platform_select_keyboard() -> InlineKeyboardMarkup:
    """Select which platforms to post to."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Instagram", callback_data=f"{PLATFORM_PREFIX}instagram"),
            InlineKeyboardButton("X", callback_data=f"{PLATFORM_PREFIX}x"),
        ],
        [
            InlineKeyboardButton("LinkedIn", callback_data=f"{PLATFORM_PREFIX}linkedin"),
            InlineKeyboardButton("TikTok", callback_data=f"{PLATFORM_PREFIX}tiktok"),
        ],
        [
            InlineKeyboardButton("All Platforms", callback_data=f"{PLATFORM_PREFIX}all"),
        ],
    ])


def onboarding_skip_keyboard(platform: str) -> InlineKeyboardMarkup:
    """Skip / Continue buttons during onboarding."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Connect", callback_data=f"onboard:connect:{platform}"),
            InlineKeyboardButton("Skip", callback_data=f"onboard:skip:{platform}"),
        ]
    ])
