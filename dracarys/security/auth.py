"""Telegram user verification — ensures only authorized users can control the bot."""

import logging

from dracarys.memory.store import MemoryStore

logger = logging.getLogger(__name__)


class AuthManager:
    """Manage authorized Telegram users."""

    def __init__(self, store: MemoryStore, allowed_users: list[int] | None = None):
        self.store = store
        self._allowed_users: set[int] = set(allowed_users or [])

    async def initialize(self):
        """Load allowed users from database preferences."""
        stored = await self.store.get_preference("allowed_telegram_users")
        if stored:
            import json
            self._allowed_users.update(json.loads(stored))

    def is_authorized(self, user_id: int) -> bool:
        """Check if a Telegram user ID is authorized."""
        # If no users are configured yet, first user is auto-authorized
        if not self._allowed_users:
            return True
        return user_id in self._allowed_users

    async def authorize_user(self, user_id: int):
        """Add a user to the authorized list."""
        self._allowed_users.add(user_id)
        import json
        await self.store.set_preference(
            "allowed_telegram_users",
            json.dumps(list(self._allowed_users)),
        )
        logger.info("Authorized Telegram user: %d", user_id)

    async def auto_authorize_first_user(self, user_id: int):
        """Auto-authorize the first user who messages the bot."""
        if not self._allowed_users:
            await self.authorize_user(user_id)
            logger.info("First user auto-authorized: %d", user_id)
