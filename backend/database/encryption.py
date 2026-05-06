"""
Encryption Utilities Module

Provides Fernet symmetric encryption for securely storing database
connection passwords. Uses ENCRYPTION_KEY from environment variables.
"""

import logging
import os
from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

# Load or generate encryption key
_ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")

if not _ENCRYPTION_KEY:
    # Auto-generate a key and warn — in production, set ENCRYPTION_KEY env var
    _ENCRYPTION_KEY = Fernet.generate_key().decode()
    logger.warning(
        "ENCRYPTION_KEY not set in environment. Generated a temporary key. "
        "Set ENCRYPTION_KEY in your .env for persistent encryption across restarts."
    )

_fernet = Fernet(_ENCRYPTION_KEY if isinstance(_ENCRYPTION_KEY, bytes) else _ENCRYPTION_KEY.encode())


def encrypt_password(plaintext: str) -> str:
    """
    Encrypt a plaintext password using Fernet symmetric encryption.

    Args:
        plaintext: The password to encrypt.

    Returns:
        Base64-encoded encrypted string.
    """
    return _fernet.encrypt(plaintext.encode()).decode()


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
        return _fernet.decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        logger.error("Failed to decrypt password — encryption key may have changed")
        raise ValueError("Failed to decrypt password. The encryption key may have changed.")
