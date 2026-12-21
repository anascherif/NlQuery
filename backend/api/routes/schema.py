"""
Schema API Route

GET  /v1/schema          Returns the schema of the default database, or of a
                         saved connection when connection_id is given.
POST /v1/schema/refresh  Re-introspects the schema (after a migration, say).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from api.deps import require_session_id, resolve_target
from api.models import SchemaColumnResponse, SchemaResponse, SchemaTableResponse

logger = logging.getLogger(__name__)
router = APIRouter()


def _target_for(connection_id: Optional[str], x_session_id: Optional[str]):
    session_id = require_session_id(x_session_id) if connection_id else None
    return resolve_target(connection_id, session_id or "")


@router.get("/schema", response_model=SchemaResponse)
def get_schema(
    connection_id: Optional[str] = Query(default=None, max_length=36, description="Connection ID to use"),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
) -> SchemaResponse:
    """
    Return the database schema: tables, columns, types, relationships,
    sample values and row counts. NLQuery's internal tables are never listed.
    """
    target = _target_for(connection_id, x_session_id)
    try:
        schema = target.schema_extractor.extract_schema()
    except Exception as e:
        logger.error(f"Schema extraction failed: {e}")
        raise HTTPException(status_code=502, detail="Could not read the database schema.") from None

    tables = []
    for table in schema.tables:
        columns = [
            SchemaColumnResponse(
                name=col.name,
                type=col.data_type,
                nullable=col.nullable,
                is_primary_key=col.is_primary_key,
                is_foreign_key=col.is_foreign_key,
                foreign_key_ref=col.foreign_key_ref,
                sample_values=col.sample_values,
            )
            for col in table.columns
        ]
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


@router.post("/schema/refresh", response_model=SchemaResponse, dependencies=[Depends(require_session_id)])
def refresh_schema(
    connection_id: Optional[str] = Query(default=None, max_length=36),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
) -> SchemaResponse:
    """Drop cached schema and embeddings, then return the fresh schema."""
    target = _target_for(connection_id, x_session_id)
    target.schema_extractor.invalidate_cache()
    return get_schema(connection_id=connection_id, x_session_id=x_session_id)
