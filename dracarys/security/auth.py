"""User verification — ensures only authorized users can control the bot.

Supports both Telegram user IDs (int) and WhatsApp phone numbers (str).
"""

import json
import logging

from dracarys.memory.store import MemoryStore

logger = logging.getLogger(__name__)


class AuthManager:
    """Manage authorized users across Telegram and WhatsApp."""

    def __init__(self, store: MemoryStore, allowed_users: list[int] | None = None):
        self.store = store
        self._allowed_telegram_users: set[int] = set(allowed_users or [])
        self._allowed_whatsapp_users: set[str] = set()

    async def initialize(self):
        """Load allowed users from database preferences."""
        stored_tg = await self.store.get_preference("allowed_telegram_users")
        if stored_tg:
            self._allowed_telegram_users.update(json.loads(stored_tg))
        stored_wa = await self.store.get_preference("allowed_whatsapp_users")
        if stored_wa:
            self._allowed_whatsapp_users.update(json.loads(stored_wa))

    def is_authorized(self, user_id: int | str) -> bool:
        """Check if a user ID (Telegram int or WhatsApp phone str) is authorized."""
        if isinstance(user_id, int):
            if not self._allowed_telegram_users:
                return True
            return user_id in self._allowed_telegram_users
        else:
            if not self._allowed_whatsapp_users:
                return True
            return user_id in self._allowed_whatsapp_users

    async def authorize_user(self, user_id: int | str):
        """Add a user to the authorized list."""
        if isinstance(user_id, int):
            self._allowed_telegram_users.add(user_id)
            await self.store.set_preference(
                "allowed_telegram_users",
                json.dumps(list(self._allowed_telegram_users)),
            )
            logger.info("Authorized Telegram user: %d", user_id)
        else:
            self._allowed_whatsapp_users.add(user_id)
            await self.store.set_preference(
                "allowed_whatsapp_users",
                json.dumps(list(self._allowed_whatsapp_users)),
            )
            logger.info("Authorized WhatsApp user: %s", user_id)

    async def auto_authorize_first_user(self, user_id: int | str):
        """Auto-authorize the first user who messages the bot (per channel)."""
        if isinstance(user_id, int):
            if not self._allowed_telegram_users:
                await self.authorize_user(user_id)
                logger.info("First Telegram user auto-authorized: %d", user_id)
        else:
            if not self._allowed_whatsapp_users:
                await self.authorize_user(user_id)
                logger.info("First WhatsApp user auto-authorized: %s", user_id)
