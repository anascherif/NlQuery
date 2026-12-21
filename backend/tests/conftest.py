"""
Shared test setup.

Tests are pure unit tests: no MySQL server and no LLM provider is needed.
Environment variables are set before any application module is imported.
"""

import os
import sys
from pathlib import Path

from cryptography.fernet import Fernet

os.environ.setdefault("MYSQL_HOST", "127.0.0.1")
os.environ.setdefault("MYSQL_PASSWORD", "test")
os.environ.setdefault("MYSQL_READONLY_PASSWORD", "test")
if not os.environ.get("ENCRYPTION_KEY"):
    os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()

# Tests must not depend on the provider keys of the machine running them
# (CI sets them to empty strings): pin a known configuration.
os.environ["OPENROUTER_API_KEY"] = "test-key"
os.environ["NVIDIA_API_KEY"] = ""
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["DEFAULT_PROVIDER"] = "openrouter"
os.environ["ALLOW_CUSTOM_MODELS"] = "false"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
