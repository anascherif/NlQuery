"""
Query API Route

POST /v1/query — Main endpoint for text-to-SQL processing.
Handles the full pipeline: generation, guardrails, execution, validation.

Handlers are plain `def` functions on purpose: the pipeline makes blocking
LLM, embedding and database calls, so FastAPI runs them in its thread pool
instead of blocking the event loop for every other request.
"""

import json
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from api.deps import rate_limit_llm, require_session_id, resolve_target
from api.models import (
    ClarificationOptionResponse,
    ConfidenceBreakdownResponse,
    ConfidenceResponse,
    GuardrailResponse,
    QueryRequest,
    QueryResponse,
)
from database.connection import get_app_session
from llm.client import LLMClient, NoProviderConfigured
from llm.providers import resolve_provider_and_model
from sql.executor import execute_query
from sql.generator import generate_sql, resolve_ambiguity, validate_sql_syntax
from sql.guardrails import SQLGuardrails
from sql.validator import back_translate_check, compute_confidence, multi_query_validation, sanity_check

logger = logging.getLogger(__name__)
router = APIRouter()

# Shared instances
_llm_client = LLMClient()
_guardrails = SQLGuardrails()

_UNSUPPORTED_MARKER = "can only generate SELECT"


@router.post("/query", response_model=QueryResponse, dependencies=[Depends(rate_limit_llm)])
def process_query(
    request: QueryRequest,
    session_id: str = Depends(require_session_id),
) -> QueryResponse:
    """
    Process a natural language query through the full NLQuery pipeline.

    Pipeline: Question → Generate SQL → Guardrails → Execute → Validate → Respond
    """
    try:
        provider, model = resolve_provider_and_model(request.provider, request.model)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None

    query_id = str(uuid.uuid4())
    response = QueryResponse(query_id=query_id, provider=provider, model=model)

    # Never silently fall back to the default database: an unknown or unsafe
    # connection is an error (404 / 400), raised before any LLM call.
    target = resolve_target(request.connection_id, session_id)
    schema_extractor = target.schema_extractor

    def guard(sql: str):
        return _guardrails.check(
            sql,
            allowed_tables=schema_extractor.table_names(),
            database_name=target.database_name,
        )

    def save(sql, explanation, confidence, exec_ms, status, warnings=None,
             blocked_reason=None, row_count=None, breakdown=None):
        _save_history(
            query_id, session_id, request.question, sql, explanation, confidence,
            exec_ms, status, warnings, blocked_reason, provider, model, row_count, breakdown,
        )

    try:
        # ── Step 1: Handle SQL override (user manually editing SQL) ──
        if request.sql_override:
            sql = request.sql_override
            response.sql = sql
            response.explanation = "User-provided SQL query (manually edited)"

            # Exactly the same guardrails as generated SQL
            gr = guard(sql)
            response.guardrail = GuardrailResponse(**gr.to_dict())

            if not gr.passed:
                response.guardrail_blocked = True
                save(sql, None, None, 0, "blocked", gr.warnings, gr.blocked_reason)
                return response

            exec_result = execute_query(gr.modified_sql, engine=target.engine)
            if exec_result.error:
                response.error = exec_result.error
                save(sql, None, None, 0, "error", gr.warnings, exec_result.error)
                return response

            response.results = exec_result.rows
            response.columns = exec_result.columns
            response.row_count = exec_result.row_count
            response.execution_time_ms = exec_result.execution_time_ms

            save(sql, response.explanation, None, exec_result.execution_time_ms, "success",
                 gr.warnings, None, exec_result.row_count)
            return response

        # ── Step 2: Generate SQL from natural language ──
        gen_result = generate_sql(
            question=request.question,
            schema_extractor=schema_extractor,
            llm_client=_llm_client,
            provider=provider,
            model=model,
        )

        # ── Step 3: Check for ambiguity / unsupported requests ──
        unsupported_msg = next((a for a in gen_result.ambiguities if _UNSUPPORTED_MARKER in a), None)
        if unsupported_msg:
            response.error = unsupported_msg
            save(None, None, None, 0, "error", [], unsupported_msg)
            return response

        if gen_result.clarification_needed:
            try:
                clarification = resolve_ambiguity(
                    question=request.question,
                    schema_extractor=schema_extractor,
                    llm_client=_llm_client,
                    provider=provider,
                    model=model,
                )
                response.clarification_needed = True
                response.clarification_options = [
                    ClarificationOptionResponse(description=opt.description, example_sql=opt.example_sql)
                    for opt in clarification.options
                ]
                save(None, None, None, 0, "clarification")
                return response
            except Exception as e:
                logger.warning(f"Ambiguity resolution failed: {e}. Proceeding with generated SQL.")

        if not gen_result.sql.strip():
            response.error = "The model could not produce a query for this question. Try rephrasing it."
            save(None, gen_result.explanation, None, 0, "error", [], response.error)
            return response

        response.sql = gen_result.sql
        response.explanation = gen_result.explanation

        # ── Step 4: Run guardrails ──
        gr = guard(gen_result.sql)
        response.guardrail = GuardrailResponse(**gr.to_dict())

        if not gr.passed:
            response.guardrail_blocked = True
            save(gen_result.sql, gen_result.explanation, None, 0, "blocked",
                 gr.warnings, gr.blocked_reason)
            return response

        # ── Step 5: Execute exactly the SQL the guardrails approved ──
        exec_result = execute_query(gr.modified_sql, engine=target.engine)

        if exec_result.error:
            response.error = exec_result.error
            save(gen_result.sql, gen_result.explanation, None, 0, "error",
                 gr.warnings, exec_result.error)
            return response

        response.results = exec_result.rows
        response.columns = exec_result.columns
        response.row_count = exec_result.row_count
        response.execution_time_ms = exec_result.execution_time_ms

        # ── Step 6: Validation & confidence scoring ──
        syntax_valid, _ = validate_sql_syntax(gen_result.sql)

        bt_score = back_translate_check(
            request.question, gr.modified_sql, _llm_client,
            provider=provider, model=model,
        )

        sanity = sanity_check(
            request.question, gr.modified_sql, exec_result, schema_extractor, _llm_client,
            provider=provider, model=model,
        )

        mq_result = None
        if request.enable_multi_query:
            mq_result = multi_query_validation(
                request.question, gen_result.sql, schema_extractor, _llm_client,
                provider=provider, model=model,
                executed_sql=gr.modified_sql,
                original_results=exec_result,
                engine=target.engine,
            )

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
        save(gen_result.sql, gen_result.explanation, confidence.overall,
             exec_result.execution_time_ms, "success", gr.warnings, None,
             exec_result.row_count, confidence.breakdown.model_dump())

    except NoProviderConfigured as e:
        response.error = str(e)
    except Exception as e:
        logger.error(f"Query processing error: {e}", exc_info=True)
        response.error = _translate_error(e)
        save(response.sql, response.explanation, None, 0, "error", [], response.error)

    return response


def _save_history(
    query_id: str, session_id: str, question: str, sql: Optional[str],
    explanation: Optional[str], confidence: Optional[float], execution_time_ms: float,
    status: str, warnings: Optional[list] = None, blocked_reason: Optional[str] = None,
    provider: Optional[str] = None, model: Optional[str] = None, row_count: Optional[int] = None,
    confidence_breakdown: Optional[dict] = None,
) -> None:
    """Save a query to the history table."""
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
                    "et": int(execution_time_ms or 0), "rc": row_count, "st": status,
                    "gw": json.dumps(warnings or []), "br": blocked_reason,
                    "p": provider, "m": model,
                },
            )
    except Exception as e:
        logger.error(f"Failed to save query history: {e}")


def _translate_error(e: Exception) -> str:
    """Map provider/network errors to short, user-facing messages."""
    error_str = str(e)

    if "402" in error_str or "Insufficient Balance" in error_str:
        return (
            "The LLM provider account has insufficient credits. "
            "Please add credits to your provider account or try a different provider."
        )
    if "401" in error_str or "Unauthorized" in error_str or "Authentication" in error_str:
        return "The API key for the LLM provider is invalid. Please check your API key and try again."
    if "403" in error_str or "Forbidden" in error_str:
        return "Access denied by the LLM provider. Your API key may not have permission to use this model."
    if "429" in error_str or "Rate limit" in error_str:
        return "The LLM provider is rate limiting requests. Please wait a moment and try again."
    if "timeout" in error_str.lower() or "timed out" in error_str.lower():
        return "The request timed out. Please try again."
    return "An unexpected error occurred. Please try again."
