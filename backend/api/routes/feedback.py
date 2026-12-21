"""
Feedback API Route

POST /v1/feedback — Record user feedback on one of the caller's own queries.
"""

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from api.deps import require_session_id
from api.models import FeedbackRequest, FeedbackResponse
from database.connection import get_app_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(
    request: FeedbackRequest,
    session_id: str = Depends(require_session_id),
) -> FeedbackResponse:
    """
    Record user feedback on a query result.

    Only the session that ran the query can rate it, and each query is
    rated once. Correct answers become verified few-shot candidates;
    incorrect ones are kept as unverified evaluation cases.
    """
    try:
        with get_app_session() as session:
            row = session.execute(
                text("""
                    SELECT question, sql_query FROM query_history
                    WHERE id = :qid AND session_id = :sid
                """),
                {"qid": request.query_id, "sid": session_id},
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Query not found")

            already = session.execute(
                text("SELECT COUNT(*) FROM query_feedback WHERE query_id = :qid"),
                {"qid": request.query_id},
            ).scalar()
            if already:
                return FeedbackResponse(success=True, message="Feedback was already recorded for this query.")

            session.execute(
                text("""
                    INSERT INTO query_feedback (id, query_id, is_correct, comment)
                    VALUES (:id, :qid, :correct, :comment)
                """),
                {
                    "id": str(uuid.uuid4()),
                    "qid": request.query_id,
                    "correct": request.is_correct,
                    "comment": request.comment,
                },
            )

            question, sql_query = row
            if question and sql_query:
                session.execute(
                    text("""
                        INSERT INTO few_shot_candidates (question, sql_query, verified, source)
                        VALUES (:q, :sql, :verified, 'feedback')
                    """),
                    {"q": question, "sql": sql_query, "verified": bool(request.is_correct)},
                )

        return FeedbackResponse(
            success=True,
            message="Thank you! Your feedback helps improve query accuracy.",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save feedback: {e}")
        return FeedbackResponse(success=False, message="Failed to save feedback. Please try again.")
