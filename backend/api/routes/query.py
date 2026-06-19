"""
Query API Route

POST /v1/query — Main endpoint for text-to-SQL processing.
Handles the full pipeline: generation, guardrails, execution, validation.
"""

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Header
from sqlalchemy import text

from api.models import (
    QueryRequest, QueryResponse, GuardrailResponse,
    ConfidenceResponse, ConfidenceBreakdownResponse,
    ClarificationOptionResponse,
)
from database.connection import get_app_session, app_engine
from database.schema_extractor import SchemaExtractor
from database.connection_manager import create_dynamic_engine
from database.encryption import decrypt_password
from llm.client import LLMClient
from sql.generator import generate_sql, resolve_ambiguity, validate_sql_syntax
from sql.guardrails import SQLGuardrails
from sql.executor import execute_query, execute_query_with_engine
from sql.validator import (
    back_translate_check, sanity_check, multi_query_validation, compute_confidence
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Shared instances
_llm_client = LLMClient()
_schema_extractor = SchemaExtractor(app_engine)
_guardrails = SQLGuardrails()


@router.post("/query", response_model=QueryResponse)
async def process_query(
    request: QueryRequest,
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
) -> QueryResponse:
    """
    Process a natural language query through the full NLQuery pipeline.

    Pipeline: Question → Generate SQL → Guardrails → Execute → Validate → Respond

    Args:
        request: QueryRequest with the natural language question.
        x_session_id: Optional session ID for history tracking.

    Returns:
        QueryResponse with SQL, results, confidence, and guardrail status.
    """
    query_id = str(uuid.uuid4())
    session_id = x_session_id or str(uuid.uuid4())
    response = QueryResponse(query_id=query_id, provider=request.provider, model=request.model)

    # Resolve dynamic connection if specified
    dynamic_engine = None
    schema_extractor = _schema_extractor
    if request.connection_id:
        dynamic_engine = _resolve_connection(request.connection_id, session_id)
        if dynamic_engine:
            schema_extractor = SchemaExtractor(dynamic_engine)

    try:
        # ── Step 1: Handle SQL override (user manually editing SQL) ──
        if request.sql_override:
            sql = request.sql_override
            response.sql = sql
            response.explanation = "User-provided SQL query (manually edited)"

            # Still run through guardrails
            gr = _guardrails.check(sql)
            response.guardrail = GuardrailResponse(**gr.to_dict())

            if not gr.passed:
                response.guardrail_blocked = True
                _save_history(query_id, session_id, request.question, sql, None, 0, 0, "blocked",
                              gr.warnings, gr.blocked_reason, request.provider, request.model)
                return response

            if dynamic_engine:
                exec_result = execute_query_with_engine(gr.modified_sql or sql, dynamic_engine)
            else:
                exec_result = execute_query(gr.modified_sql or sql)
            if exec_result.error:
                response.error = exec_result.error
                _save_history(query_id, session_id, request.question, sql, None, 0, 0, "error",
                              gr.warnings, None, request.provider, request.model)
                return response

            response.results = exec_result.rows
            response.columns = exec_result.columns
            response.row_count = exec_result.row_count
            response.execution_time_ms = exec_result.execution_time_ms

            _save_history(query_id, session_id, request.question, sql, response.explanation,
                          None, exec_result.execution_time_ms, "success", gr.warnings, None,
                          request.provider, request.model, exec_result.row_count)
            return response

        # ── Step 2: Generate SQL from natural language ──
        gen_result = generate_sql(
            question=request.question,
            schema_extractor=schema_extractor,
            llm_client=_llm_client,
            provider=request.provider,
            model=request.model,
        )

        # ── Step 3: Check for ambiguity ──
        if gen_result.clarification_needed:
            unsupported_msg = next((a for a in gen_result.ambiguities if "can only generate SELECT" in a), None)
            if unsupported_msg:
                response.error = unsupported_msg
                _save_history(query_id, session_id, request.question, None, None, None, 0,
                              "error", [], unsupported_msg, request.provider, request.model)
                return response
            try:
                clarification = resolve_ambiguity(
                    question=request.question,
                    schema_extractor=schema_extractor,
                    llm_client=_llm_client,
                    provider=request.provider,
                    model=request.model,
                )
                response.clarification_needed = True
                response.clarification_options = [
                    ClarificationOptionResponse(description=opt.description, example_sql=opt.example_sql)
                    for opt in clarification.options
                ]
                _save_history(query_id, session_id, request.question, None, None, None, 0,
                              "clarification", [], None, request.provider, request.model)
                return response
            except Exception as e:
                logger.warning(f"Ambiguity resolution failed: {e}. Proceeding with generated SQL.")

        response.sql = gen_result.sql
        response.explanation = gen_result.explanation

        # ── Step 4: Run guardrails ──
        gr = _guardrails.check(gen_result.sql)
        response.guardrail = GuardrailResponse(**gr.to_dict())

        if not gr.passed:
            response.guardrail_blocked = True
            _save_history(query_id, session_id, request.question, gen_result.sql, gen_result.explanation,
                          None, 0, "blocked", gr.warnings, gr.blocked_reason, request.provider, request.model)
            return response

        # ── Step 5: Execute query ──
        if dynamic_engine:
            exec_result = execute_query_with_engine(gr.modified_sql or gen_result.sql, dynamic_engine)
        else:
            exec_result = execute_query(gr.modified_sql or gen_result.sql)

        if exec_result.error:
            response.error = exec_result.error
            _save_history(query_id, session_id, request.question, gen_result.sql, gen_result.explanation,
                          None, 0, "error", gr.warnings, None, request.provider, request.model)
            return response

        response.results = exec_result.rows
        response.columns = exec_result.columns
        response.row_count = exec_result.row_count
        response.execution_time_ms = exec_result.execution_time_ms
        response.guardrail.warnings = gr.warnings

        # ── Step 6: Validation & confidence scoring ──
        syntax_valid, _ = validate_sql_syntax(gen_result.sql)

        # Back-translation
        bt_score = back_translate_check(
            request.question, gen_result.sql, _llm_client,
            provider=request.provider, model=request.model,
        )

        # Sanity check
        sanity = sanity_check(
            request.question, gen_result.sql, exec_result, schema_extractor, _llm_client,
            provider=request.provider, model=request.model,
        )

        # Multi-query validation (optional)
        mq_result = None
        if request.enable_multi_query:
            mq_result = multi_query_validation(
                request.question, gen_result.sql, schema_extractor, _llm_client,
                provider=request.provider, model=request.model,
            )

        # Compute final confidence
        confidence = compute_confidence(
            syntax_valid=syntax_valid,
            generation_confidence=gen_result.confidence_raw,
            back_translation_score=bt_score,
            sanity_result=sanity,
            multi_query_result=mq_result,
        )

        response.confidence = ConfidenceResponse(
            overall=confidence.overall,
            breakdown=ConfidenceBreakdownResponse(**confidence.breakdown.model_dump()),
            flags=confidence.flags,
        )

        # ── Step 7: Save to history ──
        _save_history(
            query_id, session_id, request.question, gen_result.sql, gen_result.explanation,
            confidence.overall, exec_result.execution_time_ms, "success",
            gr.warnings, None, request.provider, request.model, exec_result.row_count,
            confidence.breakdown.model_dump(),
        )

    except Exception as e:
        logger.error(f"Query processing error: {e}", exc_info=True)
        response.error = _translate_error(e)

    return response


def _resolve_connection(connection_id: str, session_id: str):
    """
    Resolve a connection_id to a SQLAlchemy engine.
    Returns None if the connection is not found or cannot be resolved.
    """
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
            if not row:
                logger.warning(f"Connection {connection_id} not found for session {session_id}")
                return None

        host, port, database, username, encrypted_pw = row
        password = decrypt_password(encrypted_pw)
        return create_dynamic_engine(host, port, database, username, password)
    except Exception as e:
        logger.error(f"Failed to resolve connection {connection_id}: {e}")
        return None


def _save_history(
    query_id: str, session_id: str, question: str, sql: Optional[str],
    explanation: Optional[str], confidence: Optional[float], execution_time_ms: float,
    status: str, warnings: list = None, blocked_reason: str = None,
    provider: str = None, model: str = None, row_count: int = None,
    confidence_breakdown: dict = None,
) -> None:
    """Save a query to the history table."""
    import json
    try:
        with get_app_session() as session:
            session.execute(
                text("""
                    INSERT INTO query_history
                    (id, session_id, question, sql_query, explanation, confidence_score,
                     confidence_breakdown, execution_time_ms, row_count, status,
                     guardrail_warnings, blocked_reason, provider, model)
                    VALUES (:id, :sid, :q, :sql, :exp, :conf, :cb, :et, :rc, :st, :gw, :br, :p, :m)
                """),
                {
                    "id": query_id, "sid": session_id, "q": question, "sql": sql,
                    "exp": explanation, "conf": confidence,
                    "cb": json.dumps(confidence_breakdown) if confidence_breakdown else None,
                    "et": int(execution_time_ms), "rc": row_count, "st": status,
                    "gw": json.dumps(warnings or []), "br": blocked_reason,
                    "p": provider, "m": model,
                },
            )
    except Exception as e:
        logger.error(f"Failed to save query history: {e}")


def _translate_error(e: Exception) -> str:
    error_str = str(e)

    if "402" in error_str or "Insufficient Balance" in error_str:
        return (
            "The LLM provider account has insufficient credits. "
            "Please add credits to your provider account or try a different provider."
        )

    if "401" in error_str or "Unauthorized" in error_str or "Authentication" in error_str:
        return (
            "The API key for the LLM provider is invalid. "
            "Please check your API key and try again."
        )

    if "403" in error_str or "Forbidden" in error_str:
        return (
            "Access denied by the LLM provider. "
            "Your API key may not have permission to use this model."
        )

    if "429" in error_str or "Rate limit" in error_str:
        return (
            "Too many requests. Please wait a moment and try again."
        )

    if "timeout" in error_str.lower() or "timed out" in error_str.lower():
        return (
            "The request timed out. Please check your internet connection and try again."
        )

    return "An unexpected error occurred. Please try again."
