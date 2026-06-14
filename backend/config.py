"""
NLQuery Configuration Module

Centralized configuration using pydantic-settings. All values are loaded
from environment variables or .env file. Zero hardcoded credentials.
"""

from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


def _find_env_file() -> str:
    """Locate .env in current dir or parent dir (project root)."""
    for candidate in [Path(".env"), Path("../.env")]:
        resolved = candidate.resolve()
        if resolved.exists():
            return str(resolved)
    return ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── MySQL Database ─────────────────────
    mysql_host: str = Field(default="localhost", description="MySQL server hostname")
    mysql_port: int = Field(default=3306, description="MySQL server port")
    mysql_database: str = Field(default="nlquery", description="MySQL database name")
    mysql_user: str = Field(default="nlquery_app", description="MySQL application user")
    mysql_password: str = Field(default="", description="MySQL application user password")
    mysql_root_password: str = Field(default="", description="MySQL root password")
    mysql_readonly_user: str = Field(default="nlquery_readonly", description="MySQL read-only user")
    mysql_readonly_password: str = Field(default="", description="MySQL read-only user password")

    # ── LLM Providers ─────────────────────
    openrouter_api_key: str = Field(default="", description="OpenRouter API key")
    nvidia_api_key: str = Field(default="", description="NVIDIA NIM API key")
    deepseek_api_key: str = Field(default="", description="DeepSeek API key")

    # ── Default LLM Settings ──────────────
    default_provider: str = Field(default="openrouter", description="Default LLM provider")
    default_model: str = Field(
        default="deepseek/deepseek-chat-v3-0324:free",
        description="Default LLM model"
    )

    # ── Embedding Model ───────────────────
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Sentence-transformers model name"
    )
    embedding_cache_dir: str = Field(
        default="./cache/embeddings",
        description="Directory for cached embeddings"
    )

    # ── Query Settings ────────────────────
    max_rows: int = Field(default=1000, description="Maximum rows returned per query")
    query_timeout_seconds: int = Field(default=30, description="Query execution timeout in seconds")

    # ── Application ───────────────────────
    app_name: str = Field(default="NLQuery", description="Application name")
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    @property
    def mysql_url(self) -> str:
        """Build the MySQL connection URL for the application user."""
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
        )

    @property
    def mysql_readonly_url(self) -> str:
        """Build the MySQL connection URL for the read-only user."""
        return (
            f"mysql+pymysql://{self.mysql_readonly_user}:{self.mysql_readonly_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
        )

    model_config = {
        "env_file": _find_env_file(),
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }


# Singleton settings instance
settings = Settings()
