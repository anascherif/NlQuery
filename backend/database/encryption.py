"""
Encryption Utilities Module

Provides Fernet symmetric encryption for securely storing database
connection passwords. Uses ENCRYPTION_KEY from environment variables.
"""

import logging
import os
from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)


def _get_fernet() -> Fernet:
    """Get or create the Fernet cipher using ENCRYPTION_KEY from environment."""
    key = os.environ.get("ENCRYPTION_KEY")
    if not key:
        key = Fernet.generate_key().decode()
        logger.warning(
            "ENCRYPTION_KEY not set in environment. Generated a temporary key. "
            "Set ENCRYPTION_KEY in your .env for persistent encryption across restarts."
        )
    return Fernet(key if isinstance(key, bytes) else key.encode())


def encrypt_password(plaintext: str) -> str:
    """
    Encrypt a plaintext password using Fernet symmetric encryption.

    Args:
        plaintext: The password to encrypt.

    Returns:
        Base64-encoded encrypted string.
    """
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_password(ciphertext: str) -> str:
    """
    Decrypt a Fernet-encrypted password.

    Args:
        ciphertext: The encrypted password string.

    Returns:
        Decrypted plaintext password.

    Raises:
        InvalidToken: If the ciphertext is invalid or the key has changed.
    """
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        logger.error("Failed to decrypt password — encryption key may have changed")
        raise ValueError("Failed to decrypt password. The encryption key may have changed.")
