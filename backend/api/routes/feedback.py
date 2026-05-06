"""
Feedback API Route

POST /v1/feedback — Record user feedback on query results.
"""

import logging
import uuid

from fastapi import APIRouter
from sqlalchemy import text

from api.models import FeedbackRequest, FeedbackResponse
from database.connection import get_app_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest) -> FeedbackResponse:
    """
    Record user feedback on a query result.

    If is_correct=True, saves as few-shot example candidate.
    If is_correct=False, saves as eval test case for improvement.

    Args:
        request: FeedbackRequest with query_id, is_correct, and optional comment.

    Returns:
        FeedbackResponse confirming the feedback was recorded.
    """
    feedback_id = str(uuid.uuid4())

    try:
        with get_app_session() as session:
            # Save feedback
            session.execute(
                text("""
                    INSERT INTO query_feedback (id, query_id, is_correct, comment)
                    VALUES (:id, :qid, :correct, :comment)
                """),
                {
                    "id": feedback_id,
                    "qid": request.query_id,
                    "correct": request.is_correct,
                    "comment": request.comment,
                },
            )

            # Get the original query for few-shot/eval storage
            result = session.execute(
                text("SELECT question, sql_query FROM query_history WHERE id = :qid"),
                {"qid": request.query_id},
            )
            row = result.fetchone()

            if row and row[0] and row[1]:
                if request.is_correct:
                    # Save as few-shot example candidate
                    session.execute(
                        text("""
                            INSERT INTO few_shot_candidates (question, sql_query, verified, source)
                            VALUES (:q, :sql, TRUE, 'feedback')
                        """),
                        {"q": row[0], "sql": row[1]},
                    )
                    logger.info(f"Positive feedback saved as few-shot candidate for query {request.query_id}")
                else:
                    # Save as eval test case (negative example)
                    session.execute(
                        text("""
                            INSERT INTO few_shot_candidates (question, sql_query, verified, source)
                            VALUES (:q, :sql, FALSE, 'feedback')
                        """),
                        {"q": row[0], "sql": row[1]},
                    )
                    logger.info(f"Negative feedback saved as eval case for query {request.query_id}")

        return FeedbackResponse(
            success=True,
            message="Thank you! Your feedback helps improve query accuracy."
        )

    except Exception as e:
        logger.error(f"Failed to save feedback: {e}")
        return FeedbackResponse(
            success=False,
            message=f"Failed to save feedback: {str(e)}"
        )
