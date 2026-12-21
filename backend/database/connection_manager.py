"""
Dynamic Database Connection Manager

Creates, tests, and caches engines for user-defined MySQL connections.

Security properties:
- SSRF protection: every address a host resolves to is checked (loopback,
  link-local / cloud metadata, multicast, reserved, NLQuery's own database,
  and optionally private ranges). The engine connects to the validated IP,
  and the host is re-validated every time a saved connection is used, which
  defeats DNS rebinding.
- Connection URLs are built with SQLAlchemy's URL.create, so credentials and
  database names cannot inject driver options (e.g. local_infile=1).
- Sessions are READ ONLY and LOCAL INFILE is disabled.
- Engines are cached per connection and disposed when evicted or deleted.
"""

import hashlib
import ipaddress
import logging
import re
import socket
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL, Engine

from config import settings

logger = logging.getLogger(__name__)

# Connection timeout in seconds
CONNECTION_TIMEOUT = 5

# Max engines kept alive for saved connections (each holds a small pool)
ENGINE_CACHE_SIZE = 16

_HOSTNAME_RE = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*\.?$")
# MySQL identifiers we accept for database and user names. Deliberately strict:
# no quotes, slashes, '?', '@' or whitespace that could alter a connection URL.
IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_$\-.]{1,64}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_$\-.]{1,32}$")


class SavedConnectionError(Exception):
    """Base class for connection resolution errors."""


class ConnectionNotFound(SavedConnectionError):
    """The connection does not exist or belongs to another session."""


class ConnectionRejected(SavedConnectionError):
    """The connection exists but failed a security check or cannot be used."""


def _internal_addresses() -> set[ipaddress._BaseAddress]:
    """Addresses of NLQuery's own MySQL server, which users may never target."""
    addresses: set[ipaddress._BaseAddress] = set()
    try:
        for info in socket.getaddrinfo(settings.mysql_host, None):
            addresses.add(ipaddress.ip_address(info[4][0]))
    except (socket.gaierror, ValueError, UnicodeError):
        pass
    return addresses


def _check_ip(ip: ipaddress._BaseAddress) -> Optional[str]:
    """Return an error message if the IP must not be connected to."""
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    if ip.is_loopback:
        return "Connections to loopback addresses are not allowed"
    if ip.is_link_local:
        return "Connections to link-local or metadata addresses are not allowed"
    if ip.is_unspecified:
        return "Connections to unspecified addresses are not allowed"
    if ip.is_multicast:
        return "Connections to multicast addresses are not allowed"
    if ip.is_reserved:
        return "Connections to reserved addresses are not allowed"
    if ip.is_private:
        if not settings.allow_private_db_hosts:
            return "Connections to private network addresses are disabled on this server"
    elif not ip.is_global:
        return "Connections to non-public addresses are not allowed"
    if ip in _internal_addresses():
        return "Connections to NLQuery's own database server are not allowed"
    return None


def resolve_and_validate_host(host: str) -> tuple[bool, str, Optional[str]]:
    """
    Validate a database host and pick the IP address to connect to.

    Args:
        host: The hostname or IP to validate.

    Returns:
        Tuple of (is_valid, error_message, ip_to_connect).
    """
    if not host or not host.strip():
        return False, "Host cannot be empty", None

    host = host.strip().lower()
    if len(host) > 253:
        return False, "Host name is too long", None

    if host in {"localhost", "localhost.localdomain", "ip6-localhost"}:
        return False, f"Connections to {host} are not allowed for security reasons", None

    # Literal IP address
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
        error = _check_ip(ip)
        if error:
            return False, error, None
        return True, "", str(ip)
    except ValueError:
        pass

    if not _HOSTNAME_RE.match(host):
        return False, "Invalid hostname format", None

    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return False, f"Cannot resolve hostname '{host}'", None

    addresses = []
    for info in infos:
        try:
            addresses.append(ipaddress.ip_address(info[4][0]))
        except ValueError:
            continue
    if not addresses:
        return False, f"Cannot resolve hostname '{host}'", None

    # Every address must be acceptable, otherwise a mixed DNS answer could
    # be used to reach an internal service.
    for ip in addresses:
        error = _check_ip(ip)
        if error:
            return False, f"Host {host} resolves to a blocked address: {error.lower()}", None

    preferred = next((a for a in addresses if a.version == 4), addresses[0])
    return True, "", str(preferred)


def validate_host(host: str) -> tuple[bool, str]:
    """Backwards-compatible wrapper returning (is_valid, error_message)."""
    ok, error, _ = resolve_and_validate_host(host)
    return ok, error


def validate_connection_fields(port: int, database: str, username: str) -> Optional[str]:
    """Validate the non-host fields of a connection. Returns an error or None."""
    if not isinstance(port, int) or port < 1 or port > 65535:
        return "Port must be between 1 and 65535"
    if not database or not IDENTIFIER_RE.match(database):
        return "Database name may only contain letters, digits, _ $ - and . (max 64)"
    if not username or not USERNAME_RE.match(username):
        return "Username may only contain letters, digits, _ $ - and . (max 32)"
    return None


def build_connection_url(
    host: str, port: int, database: str, username: str, password: str
) -> URL:
    """
    Build a MySQL connection URL from components.

    URL.create escapes every part, so no component can add query
    parameters or change the host.
    """
    return URL.create(
        "mysql+pymysql",
        username=username,
        password=password,
        host=host,
        port=port,
        database=database,
    )


def create_dynamic_engine(
    host: str, port: int, database: str, username: str, password: str,
    readonly: bool = True,
) -> Engine:
    """
    Create a SQLAlchemy engine for a dynamic connection.

    Callers must pass a host that already went through
    resolve_and_validate_host (ideally the pinned IP it returned).

    Args:
        host: Database host (validated IP preferred).
        port: Database port.
        database: Database name.
        username: Database username.
        password: Database password.
        readonly: If True, every session is set to READ ONLY on connect.

    Returns:
        SQLAlchemy Engine instance.
    """
    url = build_connection_url(host, port, database, username, password)
    engine = create_engine(
        url,
        pool_size=2,
        max_overflow=3,
        pool_timeout=CONNECTION_TIMEOUT,
        pool_recycle=1800,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": CONNECTION_TIMEOUT,
            "read_timeout": max(settings.query_timeout_seconds + 5, 10),
            "write_timeout": 10,
            "local_infile": False,
        },
        echo=False,
    )

    if readonly:
        @event.listens_for(engine, "connect")
        def _set_readonly(dbapi_conn, connection_record):  # pragma: no cover - needs MySQL
            cursor = dbapi_conn.cursor()
            try:
                cursor.execute("SET SESSION TRANSACTION READ ONLY")
            finally:
                cursor.close()

    return engine


def test_connection(
    host: str, port: int, database: str, username: str, password: str
) -> tuple[bool, str, float]:
    """
    Test a database connection by running a simple query.

    Returns:
        Tuple of (success, message, response_time_ms).
    """
    ok, error, ip = resolve_and_validate_host(host)
    if not ok:
        return False, error, 0
    field_error = validate_connection_fields(port, database, username)
    if field_error:
        return False, field_error, 0

    start = time.perf_counter()
    engine = None
    try:
        engine = create_dynamic_engine(ip, port, database, username, password)
        with engine.connect() as conn:
            version = conn.execute(text("SELECT VERSION()")).scalar()
        elapsed_ms = (time.perf_counter() - start) * 1000
        return True, f"Connected successfully (MySQL {version})", elapsed_ms

    except Exception as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        error_msg = str(e)
        logger.info(f"Connection test failed for {host}:{port}: {error_msg[:300]}")

        # Short, generic messages: raw driver errors would turn this endpoint
        # into a network scanning oracle.
        if "Access denied" in error_msg:
            return False, "Access denied: check username and password", elapsed_ms
        if "Unknown database" in error_msg:
            return False, f"Database '{database}' does not exist", elapsed_ms
        return False, f"Cannot connect to {host}:{port}", elapsed_ms
    finally:
        if engine is not None:
            engine.dispose()


# ── Engine cache for saved connections ─────────────────────────────


@dataclass
class CachedConnection:
    engine: Engine
    database: str
    fingerprint: str
    schema_extractor: object = None


class EngineCache:
    """Small thread-safe LRU of engines for saved connections."""

    def __init__(self, max_size: int = ENGINE_CACHE_SIZE):
        self._items: OrderedDict[str, CachedConnection] = OrderedDict()
        self._lock = threading.Lock()
        self._max_size = max_size

    def get(self, key: str, fingerprint: str) -> Optional[CachedConnection]:
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            if item.fingerprint != fingerprint:
                self._items.pop(key)
                item.engine.dispose()
                return None
            self._items.move_to_end(key)
            return item

    def put(self, key: str, item: CachedConnection) -> None:
        with self._lock:
            old = self._items.pop(key, None)
            if old is not None and old is not item:
                old.engine.dispose()
            self._items[key] = item
            while len(self._items) > self._max_size:
                _, evicted = self._items.popitem(last=False)
                evicted.engine.dispose()

    def evict(self, key: str) -> None:
        with self._lock:
            item = self._items.pop(key, None)
        if item is not None:
            item.engine.dispose()

    def clear(self) -> None:
        with self._lock:
            items = list(self._items.values())
            self._items.clear()
        for item in items:
            item.engine.dispose()


engine_cache = EngineCache()


def get_saved_connection(connection_id: str, session_id: str) -> CachedConnection:
    """
    Resolve a saved connection (owned by session_id) to a cached engine.

    The host is re-validated on every call, so a DNS change after the
    connection was saved cannot redirect it to an internal address.

    Raises:
        ConnectionNotFound: the connection does not exist for this session.
        ConnectionRejected: it exists but cannot be used safely.
    """
    from database.connection import get_app_session
    from database.encryption import decrypt_password

    with get_app_session() as session:
        row = session.execute(
            text("""
                SELECT host, port, db_name, username, encrypted_password
                FROM database_connections
                WHERE id = :id AND session_id = :sid
            """),
            {"id": connection_id, "sid": session_id},
        ).fetchone()
    if not row:
        raise ConnectionNotFound("Connection not found")

    host, port, database, username, encrypted_pw = row
    ok, error, ip = resolve_and_validate_host(host)
    if not ok:
        raise ConnectionRejected(error)
    field_error = validate_connection_fields(int(port), database, username)
    if field_error:
        raise ConnectionRejected(field_error)

    fingerprint = hashlib.sha256(
        f"{ip}|{port}|{database}|{username}|{encrypted_pw}".encode()
    ).hexdigest()
    cached = engine_cache.get(connection_id, fingerprint)
    if cached is not None:
        return cached

    try:
        password = decrypt_password(encrypted_pw)
    except ValueError as e:
        raise ConnectionRejected(
            "The saved password can no longer be decrypted. Delete and re-add this connection."
        ) from e

    engine = create_dynamic_engine(ip, int(port), database, username, password)
    item = CachedConnection(engine=engine, database=database, fingerprint=fingerprint)
    engine_cache.put(connection_id, item)
    return item
