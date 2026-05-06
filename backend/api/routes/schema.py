"""
Schema API Route

GET /v1/schema — Returns full database schema context.
Optionally accepts a connection_id query parameter for dynamic connections.
"""

import logging
from typing import Optional

from fastapi import APIRouter, Query, Header
from sqlalchemy import text

from api.models import SchemaResponse, SchemaTableResponse, SchemaColumnResponse
from database.connection import app_engine, get_app_session
from database.schema_extractor import SchemaExtractor
from database.connection_manager import create_dynamic_engine
from database.encryption import decrypt_password

logger = logging.getLogger(__name__)
router = APIRouter()
_schema_extractor = SchemaExtractor(app_engine)


@router.get("/schema", response_model=SchemaResponse)
async def get_schema(
    connection_id: Optional[str] = Query(default=None, description="Connection ID to use"),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
) -> SchemaResponse:
    """
    Return full database schema including tables, columns, types,
    relationships, sample values, and row counts.

    If connection_id is provided, extracts schema from that dynamic connection.
    Otherwise uses the default configured connection.
    """
    schema_extractor = _schema_extractor

    # Resolve dynamic connection if specified
    if connection_id:
        session_id = x_session_id or "anonymous"
        try:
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
                if row:
                    host, port, database, username, encrypted_pw = row
                    password = decrypt_password(encrypted_pw)
                    engine = create_dynamic_engine(host, port, database, username, password)
                    schema_extractor = SchemaExtractor(engine)
        except Exception as e:
            logger.error(f"Failed to resolve connection {connection_id}: {e}")

    schema = schema_extractor.extract_schema()

    tables = []
    for table in schema.tables:
        columns = []
        for col in table.columns:
            columns.append(SchemaColumnResponse(
                name=col.name,
                type=col.data_type,
                nullable=col.nullable,
                is_primary_key=col.is_primary_key,
                is_foreign_key=col.is_foreign_key,
                foreign_key_ref=col.foreign_key_ref,
                sample_values=col.sample_values,
            ))
        tables.append(SchemaTableResponse(
            name=table.name,
            columns=columns,
            primary_keys=table.primary_keys,
            row_count=table.row_count,
            foreign_keys=[{
                "constrained_columns": fk.constrained_columns,
                "referred_table": fk.referred_table,
                "referred_columns": fk.referred_columns,
            } for fk in table.foreign_keys],
        ))

    return SchemaResponse(tables=tables)
