"""
Encryption Utilities Module

Fernet symmetric encryption for the passwords of saved database connections.

ENCRYPTION_KEY may hold one key or a comma-separated list of keys. The first
key encrypts; every key can decrypt, so keys can be rotated without losing
existing connections (MultiFernet).
"""

import logging
import threading
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_cipher: Optional[MultiFernet] = None


def _load_cipher() -> MultiFernet:
    """Build (once) the cipher from settings.encryption_key."""
    global _cipher
    if _cipher is not None:
        return _cipher
    with _lock:
        if _cipher is not None:
            return _cipher
        from config import settings

        raw_keys = [k.strip() for k in (settings.encryption_key or "").split(",") if k.strip()]
        if not raw_keys:
            # Development fallback: one key per process, so encrypt/decrypt stay
            # consistent until restart. Saved connections will not survive a
            # restart, which is why docker-compose requires ENCRYPTION_KEY.
            raw_keys = [Fernet.generate_key().decode()]
            logger.warning(
                "ENCRYPTION_KEY is not set. Using a temporary key for this process; "
                "saved connections will be unreadable after a restart. "
                "Generate one with: python -c \"from cryptography.fernet import Fernet; "
                "print(Fernet.generate_key().decode())\""
            )
        try:
            _cipher = MultiFernet([Fernet(k.encode()) for k in raw_keys])
        except (ValueError, TypeError) as e:
            raise RuntimeError(
                "ENCRYPTION_KEY is invalid: it must be a 32-byte url-safe base64 Fernet key."
            ) from e
        return _cipher


def validate_encryption_key() -> None:
    """Fail fast at startup when ENCRYPTION_KEY is malformed."""
    _load_cipher()


def reset_cipher() -> None:
    """Forget the cached cipher (used by tests and key rotation)."""
    global _cipher
    with _lock:
        _cipher = None


def encrypt_password(plaintext: str) -> str:
    """
    Encrypt a plaintext password using Fernet symmetric encryption.

    Args:
        plaintext: The password to encrypt.

    Returns:
        Base64-encoded encrypted string.
    """
    return _load_cipher().encrypt(plaintext.encode()).decode()


def decrypt_password(ciphertext: str) -> str:
    """
    Decrypt a Fernet-encrypted password.

    Args:
        ciphertext: The encrypted password string.

    Returns:
        Decrypted plaintext password.

    Raises:
        ValueError: If the ciphertext is invalid or the key has changed.
    """
    try:
        return _load_cipher().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        logger.error("Failed to decrypt password: the encryption key may have changed")
        raise ValueError("Failed to decrypt password. The encryption key may have changed.") from None
