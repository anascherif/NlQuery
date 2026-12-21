"""
Shared API dependencies: session validation, target database resolution
and rate limiting.
"""

import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Optional

from fastapi import Header, HTTPException, Request

from config import settings
from database.connection import readonly_engine
from database.connection_manager import (
    ConnectionNotFound,
    ConnectionRejected,
    get_saved_connection,
)
from database.schema_extractor import SchemaExtractor

logger = logging.getLogger(__name__)


# ── Session ID ─────────────────────────────────────────────────────


def _parse_session_id(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        return str(uuid.UUID(value.strip()))
    except (ValueError, AttributeError):
        return None


def require_session_id(
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
) -> str:
    """Require a well-formed X-Session-ID header (a UUID).

    There is no shared "anonymous" bucket: a request without a session ID
    cannot see or change anybody's data.
    """
    session_id = _parse_session_id(x_session_id)
    if session_id is None:
        raise HTTPException(
            status_code=400,
            detail="Missing or invalid X-Session-ID header (expected a UUID).",
        )
    return session_id


# ── Target database ────────────────────────────────────────────────


_default_extractor: Optional[SchemaExtractor] = None
_default_lock = threading.Lock()


def get_default_schema_extractor() -> SchemaExtractor:
    """Schema extractor for NLQuery's own database, via the read-only account."""
    global _default_extractor
    if _default_extractor is None:
        with _default_lock:
            if _default_extractor is None:
                _default_extractor = SchemaExtractor(readonly_engine)
    return _default_extractor


@dataclass
class QueryTarget:
    """Where a query runs: engine (None = built-in read-only engine) and schema."""
    engine: object
    schema_extractor: SchemaExtractor
    database_name: str
    connection_id: Optional[str] = None


def resolve_target(connection_id: Optional[str], session_id: str) -> QueryTarget:
    """Resolve an optional saved connection into a QueryTarget.

    Raises HTTP 404 when the connection does not belong to the session and
    HTTP 400 when it cannot be used safely. It never silently falls back to
    the default database.
    """
    if not connection_id:
        return QueryTarget(
            engine=None,
            schema_extractor=get_default_schema_extractor(),
            database_name=settings.mysql_database,
        )
    try:
        cached = get_saved_connection(connection_id, session_id)
    except ConnectionNotFound:
        raise HTTPException(status_code=404, detail="Connection not found") from None
    except ConnectionRejected as e:
        raise HTTPException(status_code=400, detail=str(e)) from None
    except Exception as e:
        logger.error(f"Failed to resolve connection {connection_id}: {e}")
        raise HTTPException(status_code=502, detail="Could not open the selected connection") from None

    if cached.schema_extractor is None:
        cached.schema_extractor = SchemaExtractor(cached.engine)
    return QueryTarget(
        engine=cached.engine,
        schema_extractor=cached.schema_extractor,
        database_name=cached.database,
        connection_id=connection_id,
    )


# ── Rate limiting ──────────────────────────────────────────────────


class SlidingWindowRateLimiter:
    """In-memory sliding-window limiter (per process).

    Good enough for a single-node deployment; put a shared store (Redis)
    behind it if you run several replicas.
    """

    def __init__(self, limit_per_minute: int, window_seconds: float = 60.0):
        self.limit = limit_per_minute
        self.window = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> Optional[int]:
        """Record a hit. Returns None if allowed, else seconds to wait."""
        if self.limit <= 0:
            return None
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1, int(self.window - (now - hits[0])) + 1)
            hits.append(now)
            if len(self._hits) > 10_000:
                # Drop idle keys so memory stays bounded.
                for k in [k for k, v in self._hits.items() if not v]:
                    del self._hits[k]
            return None


llm_rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_per_minute)
connection_rate_limiter = SlidingWindowRateLimiter(max(settings.rate_limit_per_minute, 10))


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _enforce(limiter: SlidingWindowRateLimiter, request: Request, session_id: Optional[str]) -> None:
    for key in filter(None, [f"ip:{_client_key(request)}", f"sid:{session_id}" if session_id else None]):
        retry_after = limiter.hit(key)
        if retry_after is not None:
            raise HTTPException(
                status_code=429,
                detail=f"Too many requests. Please wait {retry_after}s and try again.",
                headers={"Retry-After": str(retry_after)},
            )


def rate_limit_llm(request: Request, x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID")) -> None:
    """Dependency limiting LLM-backed endpoints per client IP and session."""
    _enforce(llm_rate_limiter, request, _parse_session_id(x_session_id))


def rate_limit_connections(
    request: Request, x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID")
) -> None:
    """Dependency limiting connection create/test (they open network sockets)."""
    _enforce(connection_rate_limiter, request, _parse_session_id(x_session_id))
