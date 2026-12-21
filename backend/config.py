"""
NLQuery Configuration Module

Centralized configuration using pydantic-settings. All values are loaded
from environment variables or .env file. Zero hardcoded credentials.
"""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy.engine import URL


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
    enable_docs: bool = Field(default=True, description="Serve the OpenAPI docs at /docs")

    # ── Security ──────────────────────────
    encryption_key: str = Field(
        default="",
        description=(
            "Fernet key(s) used to encrypt saved connection passwords. "
            "Comma-separated to rotate: the first key encrypts, all keys decrypt."
        ),
    )
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        description="Comma-separated list of origins allowed to call the API",
    )
    rate_limit_per_minute: int = Field(
        default=20, ge=0, description="Max LLM-backed requests per client per minute (0 disables)"
    )
    allow_private_db_hosts: bool = Field(
        default=True,
        description="Allow saved connections to private network ranges (10/8, 172.16/12, 192.168/16)",
    )
    allow_custom_models: bool = Field(
        default=False,
        description="Allow clients to request models outside each provider's allowlist",
    )
    max_question_length: int = Field(default=2000, description="Max characters in a question")

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS origins as a clean list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def mysql_url(self) -> URL:
        """Build the MySQL connection URL for the application user.

        URL.create escapes every component, so passwords containing
        characters such as @ / ? # cannot break or rewrite the URL.
        """
        return URL.create(
            "mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
        )

    @property
    def mysql_readonly_url(self) -> URL:
        """Build the MySQL connection URL for the read-only user."""
        return URL.create(
            "mysql+pymysql",
            username=self.mysql_readonly_user,
            password=self.mysql_readonly_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
        )

    model_config = {
        "env_file": _find_env_file(),
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }


# Singleton settings instance
settings = Settings()
