"""
Database Connections API Routes

CRUD endpoints for managing dynamic database connections.
Supports creating, listing, deleting, testing, and setting default connections.
"""

import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from api.deps import rate_limit_connections, require_session_id
from api.models import (
    ConnectionCreateRequest,
    ConnectionListResponse,
    ConnectionResponse,
    ConnectionTestResponse,
)
from database.connection import get_app_session
from database.connection_manager import (
    engine_cache,
    resolve_and_validate_host,
    test_connection,
    validate_connection_fields,
)
from database.encryption import decrypt_password, encrypt_password

# Cap how many connections one session can store.
MAX_CONNECTIONS_PER_SESSION = 20

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/connections", response_model=ConnectionResponse, dependencies=[Depends(rate_limit_connections)])
def create_connection(
    request: ConnectionCreateRequest,
    session_id: str = Depends(require_session_id),
) -> ConnectionResponse:
    """
    Save a new database connection.

    Validates the host, encrypts the password, and stores the connection.
    The first connection created is automatically set as default.
    """
    # Validate host for SSRF protection, then the other fields
    valid, error, _ = resolve_and_validate_host(request.host)
    if not valid:
        raise HTTPException(status_code=400, detail=error)
    field_error = validate_connection_fields(request.port, request.database, request.username)
    if field_error:
        raise HTTPException(status_code=400, detail=field_error)

    conn_id = str(uuid.uuid4())
    encrypted_pw = encrypt_password(request.password)

    # Check if this should be the default (first connection)
    is_default = request.is_default

    with get_app_session() as session:
        # If this is marked as default, unset other defaults first
        if is_default:
            session.execute(
                text("UPDATE database_connections SET is_default = FALSE WHERE session_id = :sid"),
                {"sid": session_id},
            )

        # Check if user has any connections yet — if not, make this the default
        count = session.execute(
            text("SELECT COUNT(*) FROM database_connections WHERE session_id = :sid"),
            {"sid": session_id},
        ).scalar()

        if count >= MAX_CONNECTIONS_PER_SESSION:
            raise HTTPException(
                status_code=400,
                detail=f"You can save at most {MAX_CONNECTIONS_PER_SESSION} connections.",
            )
        if count == 0:
            is_default = True

        session.execute(
            text("""
                INSERT INTO database_connections
                (id, session_id, name, host, port, db_name, username, encrypted_password,
                 is_default, status, created_at, updated_at)
                VALUES (:id, :sid, :name, :host, :port, :db, :user, :pw,
                        :default, 'untested', :now, :now)
            """),
            {
                "id": conn_id, "sid": session_id,
                "name": request.name, "host": request.host,
                "port": request.port, "db": request.database,
                "user": request.username, "pw": encrypted_pw,
                "default": is_default,
                "now": datetime.now(UTC),
            },
        )

    return ConnectionResponse(
        id=conn_id,
        name=request.name,
        host=request.host,
        port=request.port,
        database=request.database,
        username=request.username,
        is_default=is_default,
        status="untested",
        last_tested=None,
        created_at=datetime.now(UTC).isoformat(),
    )


@router.get("/connections", response_model=ConnectionListResponse)
def list_connections(
    session_id: str = Depends(require_session_id),
) -> ConnectionListResponse:
    """
    List all saved database connections for the current session.
    Passwords are never returned in the response.
    """

    with get_app_session() as session:
        result = session.execute(
            text("""
                SELECT id, name, host, port, db_name, username,
                       is_default, status, last_tested, created_at
                FROM database_connections
                WHERE session_id = :sid
                ORDER BY is_default DESC, created_at ASC
            """),
            {"sid": session_id},
        )
        rows = result.fetchall()

    connections = []
    for row in rows:
        connections.append(ConnectionResponse(
            id=row[0],
            name=row[1],
            host=row[2],
            port=row[3],
            database=row[4],
            username=row[5],
            is_default=bool(row[6]),
            status=row[7],
            last_tested=row[8].isoformat() if row[8] else None,
            created_at=row[9].isoformat() if row[9] else None,
        ))

    return ConnectionListResponse(connections=connections, total=len(connections))


@router.delete("/connections/{connection_id}")
def delete_connection(
    connection_id: str,
    session_id: str = Depends(require_session_id),
):
    """
    Delete a saved database connection.
    If the deleted connection was the default, promote the next oldest connection.
    """

    with get_app_session() as session:
        # Check ownership
        result = session.execute(
            text("SELECT is_default FROM database_connections WHERE id = :id AND session_id = :sid"),
            {"id": connection_id, "sid": session_id},
        )
        row = result.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Connection not found")

        was_default = bool(row[0])

        # Delete the connection
        session.execute(
            text("DELETE FROM database_connections WHERE id = :id AND session_id = :sid"),
            {"id": connection_id, "sid": session_id},
        )

        # If it was the default, promote the oldest remaining connection
        if was_default:
            session.execute(
                text("""
                    UPDATE database_connections
                    SET is_default = TRUE
                    WHERE session_id = :sid
                    ORDER BY created_at ASC
                    LIMIT 1
                """),
                {"sid": session_id},
            )

    # Close any pooled sockets to that database right away.
    engine_cache.evict(connection_id)
    return {"success": True, "message": "Connection deleted"}


@router.post(
    "/connections/{connection_id}/test",
    response_model=ConnectionTestResponse,
    dependencies=[Depends(rate_limit_connections)],
)
def test_connection_endpoint(
    connection_id: str,
    session_id: str = Depends(require_session_id),
) -> ConnectionTestResponse:
    """
    Test a saved database connection by running a simple query.
    Updates the connection's status and last_tested timestamp.
    """

    with get_app_session() as session:
        result = session.execute(
            text("""
                SELECT host, port, db_name, username, encrypted_password
                FROM database_connections
                WHERE id = :id AND session_id = :sid
            """),
            {"id": connection_id, "sid": session_id},
        )
        row = result.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Connection not found")

    host, port, database, username, encrypted_pw = row
    try:
        password = decrypt_password(encrypted_pw)
    except ValueError:
        success, message, elapsed_ms = (
            False,
            "The saved password can no longer be decrypted. Delete and re-add this connection.",
            0.0,
        )
    else:
        success, message, elapsed_ms = test_connection(host, port, database, username, password)

    # Update status
    new_status = "connected" if success else "failed"
    now = datetime.now(UTC)

    with get_app_session() as session:
        session.execute(
            text("""
                UPDATE database_connections
                SET status = :status, last_tested = :now, updated_at = :now
                WHERE id = :id AND session_id = :sid
            """),
            {"status": new_status, "now": now, "id": connection_id, "sid": session_id},
        )

    return ConnectionTestResponse(
        success=success,
        message=message,
        response_time_ms=round(elapsed_ms, 1),
        status=new_status,
    )


@router.post("/connections/{connection_id}/set-default")
def set_default_connection(
    connection_id: str,
    session_id: str = Depends(require_session_id),
):
    """
    Set a connection as the default for the current session.
    Unsets any previously default connection.
    """

    with get_app_session() as session:
        # Verify connection exists
        result = session.execute(
            text("SELECT id FROM database_connections WHERE id = :id AND session_id = :sid"),
            {"id": connection_id, "sid": session_id},
        )
        if not result.fetchone():
            raise HTTPException(status_code=404, detail="Connection not found")

        # Unset all defaults for this session
        session.execute(
            text("UPDATE database_connections SET is_default = FALSE WHERE session_id = :sid"),
            {"sid": session_id},
        )

        # Set the new default
        session.execute(
            text("UPDATE database_connections SET is_default = TRUE WHERE id = :id AND session_id = :sid"),
            {"id": connection_id, "sid": session_id},
        )

    return {"success": True, "message": "Default connection updated"}
