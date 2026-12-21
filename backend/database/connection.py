"""
Database Connection Module

Provides SQLAlchemy engine and session management for both read-write
(application) and read-only (query execution) database connections.
"""

import logging
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from config import settings

logger = logging.getLogger(__name__)


def _create_engine(url, readonly: bool = False) -> Engine:
    """
    Create a SQLAlchemy engine with connection pooling.

    Args:
        url: Database connection URL.
        readonly: If True, applies read-only session settings.

    Returns:
        Configured SQLAlchemy Engine instance.
    """
    engine = create_engine(
        url,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        pool_recycle=3600,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10, "local_infile": False},
        # Never echo SQL parameters: they include encrypted credentials.
        echo=False,
    )

    if readonly:
        @event.listens_for(engine, "connect")
        def set_readonly(dbapi_conn, connection_record):
            """Set the connection to read-only mode at the MySQL level."""
            cursor = dbapi_conn.cursor()
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.close()

    return engine


# Application read-write engine and session
app_engine = _create_engine(settings.mysql_url, readonly=False)
AppSessionLocal = sessionmaker(bind=app_engine, autocommit=False, autoflush=False)

# Read-only engine and session for safe query execution
readonly_engine = _create_engine(settings.mysql_readonly_url, readonly=True)
ReadonlySessionLocal = sessionmaker(bind=readonly_engine, autocommit=False, autoflush=False)


@contextmanager
def get_app_session() -> Generator[Session, None, None]:
    """
    Context manager for application database sessions (read-write).

    Yields:
        SQLAlchemy Session for read-write operations.
    """
    session = AppSessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def get_readonly_session() -> Generator[Session, None, None]:
    """
    Context manager for read-only database sessions.
    Always rolls back the transaction for defense-in-depth safety.

    Yields:
        SQLAlchemy Session for read-only operations.
    """
    session = ReadonlySessionLocal()
    try:
        yield session
    finally:
        # Always rollback — defense-in-depth even for SELECT queries
        session.rollback()
        session.close()


def check_database_health() -> bool:
    """
    Verify database connectivity with a simple ping query.

    Returns:
        True if database is reachable, False otherwise.
    """
    try:
        with get_app_session() as session:
            session.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False


def init_system_tables(engine: Engine) -> None:
    """
    Create system tables required by NLQuery (query history, feedback, guardrail logs).
    These are created programmatically rather than in seed.sql to keep concerns separated.

    Args:
        engine: SQLAlchemy Engine to create tables on.
    """
    create_statements = [
        """
        CREATE TABLE IF NOT EXISTS query_history (
            id VARCHAR(36) PRIMARY KEY,
            session_id VARCHAR(36) NOT NULL,
            question TEXT NOT NULL,
            sql_query TEXT,
            explanation TEXT,
            confidence_score FLOAT,
            confidence_breakdown JSON,
            execution_time_ms INT,
            row_count INT,
            status ENUM('success', 'blocked', 'error', 'clarification') NOT NULL DEFAULT 'success',
            guardrail_warnings JSON,
            blocked_reason TEXT,
            provider VARCHAR(50),
            model VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_session_id (session_id),
            INDEX idx_created_at (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS query_feedback (
            id VARCHAR(36) PRIMARY KEY,
            query_id VARCHAR(36) NOT NULL,
            is_correct BOOLEAN NOT NULL,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (query_id) REFERENCES query_history(id) ON DELETE CASCADE,
            INDEX idx_query_id (query_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS guardrail_log (
            id INT AUTO_INCREMENT PRIMARY KEY,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            original_sql TEXT NOT NULL,
            rule_triggered VARCHAR(100) NOT NULL,
            reason TEXT NOT NULL,
            INDEX idx_timestamp (timestamp),
            INDEX idx_rule (rule_triggered)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS few_shot_candidates (
            id INT AUTO_INCREMENT PRIMARY KEY,
            question TEXT NOT NULL,
            sql_query TEXT NOT NULL,
            verified BOOLEAN DEFAULT FALSE,
            source ENUM('feedback', 'eval') NOT NULL DEFAULT 'feedback',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS database_connections (
            id VARCHAR(36) PRIMARY KEY,
            session_id VARCHAR(36) NOT NULL,
            name VARCHAR(255) NOT NULL,
            host VARCHAR(255) NOT NULL,
            port INT NOT NULL DEFAULT 3306,
            db_name VARCHAR(255) NOT NULL,
            username VARCHAR(255) NOT NULL,
            encrypted_password TEXT NOT NULL,
            is_default BOOLEAN DEFAULT FALSE,
            status ENUM('connected', 'failed', 'untested') DEFAULT 'untested',
            last_tested TIMESTAMP NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_session_id (session_id),
            INDEX idx_is_default (session_id, is_default)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
    ]

    with engine.connect() as conn:
        for stmt in create_statements:
            conn.execute(text(stmt))
        conn.commit()
    logger.info("System tables initialized successfully")
