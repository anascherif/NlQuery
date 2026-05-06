"""
Schema API Route

GET /v1/schema — Returns full database schema context.
"""

import logging
from fastapi import APIRouter
from api.models import SchemaResponse, SchemaTableResponse, SchemaColumnResponse
from database.connection import app_engine
from database.schema_extractor import SchemaExtractor

logger = logging.getLogger(__name__)
router = APIRouter()
_schema_extractor = SchemaExtractor(app_engine)


@router.get("/schema", response_model=SchemaResponse)
async def get_schema() -> SchemaResponse:
    """
    Return full database schema including tables, columns, types,
    relationships, sample values, and row counts.
    """
    schema = _schema_extractor.extract_schema()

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
