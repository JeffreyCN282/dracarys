"""Credential encryption using Fernet symmetric encryption."""

import logging
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

_KEY_FILE = Path("/app/data/encryption.key")


def _is_valid_fernet_key(key_bytes: bytes) -> bool:
    """Check whether key_bytes is a valid Fernet key."""
    try:
        Fernet(key_bytes)
        return True
    except (ValueError, TypeError):
        return False


class CredentialManager:
    """Encrypt and decrypt platform credentials at rest."""

    def __init__(self, key: str | None = None):
        self.key = self._resolve_key(key)
        self.cipher = Fernet(self.key)

    @staticmethod
    def _resolve_key(key: str | None) -> bytes:
        """Return a valid Fernet key, auto-generating and persisting if needed."""
        # 1. Use explicitly provided key if it's valid
        if key and key.strip():
            candidate = key.strip().encode()
            if _is_valid_fernet_key(candidate):
                return candidate
            logger.warning("Provided ENCRYPTION_KEY is invalid, ignoring it")

        # 2. Load from saved key file
        if _KEY_FILE.exists():
            try:
                saved = _KEY_FILE.read_text().strip()
                if saved:
                    candidate = saved.encode()
                    if _is_valid_fernet_key(candidate):
                        logger.info("Loaded encryption key from %s", _KEY_FILE)
                        return candidate
                    logger.warning("Saved key in %s is invalid, regenerating", _KEY_FILE)
            except OSError:
                logger.warning("Could not read %s, regenerating key", _KEY_FILE)

        # 3. Auto-generate and persist
        new_key = Fernet.generate_key()
        try:
            _KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            _KEY_FILE.write_text(new_key.decode())
            os.chmod(_KEY_FILE, 0o600)
            logger.info("Generated new encryption key and saved to %s", _KEY_FILE)
        except OSError as exc:
            logger.warning("Could not save encryption key to %s: %s", _KEY_FILE, exc)
        return new_key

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
