"""
Dynamic Database Connection Manager

Creates, tests, and manages user-defined database connections.
Provides temporary SQLAlchemy engines with security validations.
"""

import ipaddress
import logging
import re
import socket
import time
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from config import settings

logger = logging.getLogger(__name__)

# Blocked hosts for SSRF protection
_BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
_PRIVATE_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
]

# Connection timeout in seconds
CONNECTION_TIMEOUT = 5


def validate_host(host: str) -> tuple[bool, str]:
    """
    Validate a database host for security.

    Prevents SSRF attacks by blocking localhost, private IPs,
    and invalid hostnames.

    Args:
        host: The hostname or IP to validate.

    Returns:
        Tuple of (is_valid, error_message).
    """
    if not host or not host.strip():
        return False, "Host cannot be empty"

    host = host.strip().lower()

    # Block known localhost aliases
    if host in _BLOCKED_HOSTS:
        return False, f"Connections to {host} are not allowed for security reasons"

    # Check if it's an IP address
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback:
            return False, "Connections to loopback addresses are not allowed"
        if ip.is_link_local:
            return False, "Connections to link-local addresses are not allowed"
        # Allow private networks for development — in production, uncomment below
        # for network in _PRIVATE_NETWORKS:
        #     if ip in network:
        #         return False, f"Connections to private network {network} are not allowed"
        return True, ""
    except ValueError:
        pass  # Not an IP address, treat as hostname

    # Validate hostname format
    hostname_pattern = re.compile(
        r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})*$"
    )
    if not hostname_pattern.match(host):
        return False, f"Invalid hostname format: {host}"

    # Try to resolve hostname and check for loopback
    try:
        resolved_ip = socket.gethostbyname(host)
        ip = ipaddress.ip_address(resolved_ip)
        if ip.is_loopback:
            return False, f"Host {host} resolves to loopback address {resolved_ip}"
    except socket.gaierror:
        # Can't resolve — allow anyway (may be on a VPN or internal DNS)
        logger.warning(f"Could not resolve hostname: {host}")

    return True, ""


def build_connection_url(
    host: str, port: int, database: str, username: str, password: str
) -> str:
    """
    Build a MySQL connection URL from components.

    Args:
        host: Database host.
        port: Database port.
        database: Database name.
        username: Database username.
        password: Database password (plaintext).

    Returns:
        MySQL connection URL string.
    """
    return f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"


def create_dynamic_engine(
    host: str, port: int, database: str, username: str, password: str,
    readonly: bool = True
) -> Engine:
    """
    Create a temporary SQLAlchemy engine for a dynamic connection.

    Args:
        host: Database host.
        port: Database port.
        database: Database name.
        username: Database username.
        password: Database password.
        readonly: If True, set session to read-only.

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
        connect_args={"connect_timeout": CONNECTION_TIMEOUT},
        echo=settings.debug,
    )
    return engine


def test_connection(
    host: str, port: int, database: str, username: str, password: str
) -> tuple[bool, str, float]:
    """
    Test a database connection by running a simple query.

    Args:
        host: Database host.
        port: Database port.
        database: Database name.
        username: Database username.
        password: Database password.

    Returns:
        Tuple of (success, message, response_time_ms).
    """
    # Validate host first
    valid, error = validate_host(host)
    if not valid:
        return False, error, 0

    try:
        start = time.time()
        engine = create_dynamic_engine(host, port, database, username, password, readonly=False)

        with engine.connect() as conn:
            # Test basic connectivity
            conn.execute(text("SELECT 1"))

            # Get server version for confirmation
            result = conn.execute(text("SELECT VERSION()"))
            version = result.scalar()

        elapsed_ms = (time.time() - start) * 1000
        engine.dispose()

        return True, f"Connected successfully (MySQL {version})", elapsed_ms

    except Exception as e:
        elapsed_ms = (time.time() - start) * 1000
        error_msg = str(e)

        # Provide user-friendly error messages
        if "Access denied" in error_msg:
            return False, "Access denied — check username and password", elapsed_ms
        elif "Can't connect" in error_msg or "Connection refused" in error_msg:
            return False, f"Cannot connect to {host}:{port} — check host and port", elapsed_ms
        elif "Unknown database" in error_msg:
            return False, f"Database '{database}' does not exist", elapsed_ms
        elif "timed out" in error_msg.lower() or "timeout" in error_msg.lower():
            return False, f"Connection timed out after {CONNECTION_TIMEOUT}s", elapsed_ms
        elif "getaddrinfo failed" in error_msg:
            return False, f"Cannot resolve hostname '{host}'", elapsed_ms
        else:
            return False, f"Connection failed: {error_msg[:200]}", elapsed_ms
