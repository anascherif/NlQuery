"""
History API Route

GET /v1/history — Returns query history for a session.
"""

import json
import logging
from typing import Optional

from fastapi import APIRouter, Header, Query
from sqlalchemy import text

from api.models import HistoryResponse, HistoryItem
from database.connection import get_app_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/history", response_model=HistoryResponse)
async def get_history(
    limit: int = Query(default=20, ge=1, le=100, description="Number of history items to return"),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
) -> HistoryResponse:
    """
    Return the last N queries for a session.

    Args:
        limit: Maximum number of history items to return.
        x_session_id: Session ID to filter history by.

    Returns:
        HistoryResponse with query history items.
    """
    try:
        with get_app_session() as session:
            if x_session_id:
                result = session.execute(
                    text("""
                        SELECT id, question, sql_query, confidence_score, status, 
                               created_at, execution_time_ms, row_count
                        FROM query_history
                        WHERE session_id = :sid
                        ORDER BY created_at DESC
                        LIMIT :limit
                    """),
                    {"sid": x_session_id, "limit": limit},
                )
            else:
                result = session.execute(
                    text("""
                        SELECT id, question, sql_query, confidence_score, status,
                               created_at, execution_time_ms, row_count
                        FROM query_history
                        ORDER BY created_at DESC
                        LIMIT :limit
                    """),
                    {"limit": limit},
                )

            rows = result.fetchall()
            items = []
            for row in rows:
                items.append(HistoryItem(
                    query_id=row[0],
                    question=row[1],
                    sql=row[2],
                    confidence=float(row[3]) if row[3] else None,
                    status=row[4],
                    timestamp=row[5].isoformat() if row[5] else "",
                    execution_time_ms=float(row[6]) if row[6] else None,
                    row_count=row[7],
                ))

            # Get total count
            count_result = session.execute(text("SELECT COUNT(*) FROM query_history"))
            total = count_result.scalar() or 0

            return HistoryResponse(items=items, total=total)

    except Exception as e:
        logger.error(f"Failed to fetch history: {e}")
        return HistoryResponse(items=[], total=0)
