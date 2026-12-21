"""
History API Route

GET /v1/history — Returns query history for the caller's session only.
"""

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text

from api.deps import require_session_id
from api.models import HistoryItem, HistoryResponse
from database.connection import get_app_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/history", response_model=HistoryResponse)
def get_history(
    limit: int = Query(default=20, ge=1, le=100, description="Number of history items to return"),
    session_id: str = Depends(require_session_id),
) -> HistoryResponse:
    """
    Return the last N queries of the calling session.

    A session ID is required: without one this endpoint used to return
    every user's questions and SQL.
    """
    try:
        with get_app_session() as session:
            rows = session.execute(
                text("""
                    SELECT id, question, sql_query, confidence_score, status,
                           created_at, execution_time_ms, row_count
                    FROM query_history
                    WHERE session_id = :sid
                    ORDER BY created_at DESC
                    LIMIT :limit
                """),
                {"sid": session_id, "limit": limit},
            ).fetchall()

            items = [
                HistoryItem(
                    query_id=row[0],
                    question=row[1],
                    sql=row[2],
                    confidence=float(row[3]) if row[3] is not None else None,
                    status=row[4],
                    timestamp=row[5].isoformat() if row[5] else "",
                    execution_time_ms=float(row[6]) if row[6] is not None else None,
                    row_count=row[7],
                )
                for row in rows
            ]

            total = session.execute(
                text("SELECT COUNT(*) FROM query_history WHERE session_id = :sid"),
                {"sid": session_id},
            ).scalar() or 0

            return HistoryResponse(items=items, total=total)

    except Exception as e:
        logger.error(f"Failed to fetch history: {e}")
        return HistoryResponse(items=[], total=0)
