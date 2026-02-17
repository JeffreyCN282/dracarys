"""Credential encryption using Fernet symmetric encryption."""

import logging
import os

from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)


class CredentialManager:
    """Encrypt and decrypt platform credentials at rest."""

    def __init__(self, key: str | None = None):
        if key:
            self.key = key.encode() if isinstance(key, str) else key
        else:
            # Auto-generate key on first run
            self.key = Fernet.generate_key()
            logger.warning(
                "No encryption key provided. Generated a new one. "
                "Set ENCRYPTION_KEY=%s in your .env file to persist it.",
                self.key.decode(),
            )
        self.cipher = Fernet(self.key)

    def encrypt(self, data: str) -> str:
        """Encrypt a string and return the encrypted token."""
        return self.cipher.encrypt(data.encode()).decode()

    def decrypt(self, token: str) -> str:
        """Decrypt an encrypted token back to the original string."""
        return self.cipher.decrypt(token.encode()).decode()

    @staticmethod
    def generate_key() -> str:
        """Generate a new Fernet encryption key."""
        return Fernet.generate_key().decode()
