"""
Hallucination Detection & Confidence Scoring Module

Implements multi-signal validation: back-translation, sanity checks,
multi-query agreement, and weighted confidence scoring.
"""

import logging
from typing import Optional

import numpy as np
from pydantic import BaseModel, Field

from llm.client import LLMClient
from llm.prompts import (
    BACK_TRANSLATION_SYSTEM, BACK_TRANSLATION_USER,
    SANITY_CHECK_SYSTEM, SANITY_CHECK_USER,
    ALTERNATIVE_QUERY_SYSTEM, ALTERNATIVE_QUERY_USER,
)
from sql.executor import ExecutionResult, execute_query
from sql.guardrails import SQLGuardrails
from database.schema_extractor import SchemaExtractor

logger = logging.getLogger(__name__)


class SanityResult(BaseModel):
    """Result of a sanity check on query results."""
    is_sane: bool = Field(default=True)
    issues: list[str] = Field(default_factory=list)
    explanation: str = Field(default="")
    score: float = Field(default=1.0, ge=0.0, le=1.0)


class MultiQueryResult(BaseModel):
    """Result of multi-query validation."""
    query_a: str = ""
    query_b: str = ""
    results_match: bool = False
    agreement_score: float = 0.0


class ConfidenceBreakdown(BaseModel):
    """Detailed breakdown of confidence scoring signals."""
    syntax_validity: float = 0.0
    generation_confidence: float = 0.0
    back_translation_alignment: float = 0.0
    sanity_check_score: float = 0.0
    multi_query_agreement: float = 0.0


class ConfidenceScore(BaseModel):
    """Final confidence score with breakdown and flags."""
    overall: float = 0.0
    breakdown: ConfidenceBreakdown = Field(default_factory=ConfidenceBreakdown)
    flags: list[str] = Field(default_factory=list)


def back_translate_check(
    original_question: str,
    sql: str,
    llm_client: LLMClient,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> float:
    """
    Verify SQL correctness via back-translation alignment.

    Asks the LLM what question the SQL answers, then compares embeddings
    of the original question and the back-translated question.

    Args:
        original_question: The user's original natural language question.
        sql: The generated SQL query.
        llm_client: LLMClient for the back-translation call.
        provider: Optional provider override.
        model: Optional model override.

    Returns:
        Alignment score between 0.0 and 1.0.
    """
    try:
        messages = [
            {"role": "system", "content": BACK_TRANSLATION_SYSTEM},
            {"role": "user", "content": BACK_TRANSLATION_USER.format(sql=sql)},
        ]
        back_translated = llm_client.complete(messages=messages, provider=provider, model=model)

        if not back_translated:
            return 0.5

        # Compute semantic similarity using embeddings
        try:
            from sentence_transformers import SentenceTransformer
            from config import settings
            model_st = SentenceTransformer(settings.embedding_model)
            embeddings = model_st.encode([original_question, back_translated])
            cos_sim = float(np.dot(embeddings[0], embeddings[1]) / (
                np.linalg.norm(embeddings[0]) * np.linalg.norm(embeddings[1]) + 1e-8
            ))
            alignment_score = max(0.0, min(1.0, cos_sim))
        except Exception as e:
            logger.warning(f"Embedding comparison failed, using fallback: {e}")
            # Fallback: simple word overlap
            orig_words = set(original_question.lower().split())
            back_words = set(back_translated.lower().split())
            if orig_words:
                alignment_score = len(orig_words & back_words) / len(orig_words)
            else:
                alignment_score = 0.5

        if alignment_score < 0.6:
            logger.warning(
                f"Back-translation alignment low: {alignment_score:.3f}. "
                f"Original: '{original_question}', Back: '{back_translated}'"
            )

        return alignment_score

    except Exception as e:
        logger.error(f"Back-translation check failed: {e}")
        return 0.5


def sanity_check(
    question: str,
    sql: str,
    results: ExecutionResult,
    schema_extractor: SchemaExtractor,
    llm_client: LLMClient,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> SanityResult:
    """
    Validate query results for plausibility.

    Performs both rule-based and LLM-based sanity checks.

    Args:
        question: Original natural language question.
        sql: Generated SQL query.
        results: Query execution results.
        schema_extractor: SchemaExtractor for context.
        llm_client: LLMClient for LLM-based checks.
        provider: Optional provider override.
        model: Optional model override.

    Returns:
        SanityResult with pass/fail and issues.
    """
    sanity = SanityResult()
    issues = []

    # Rule-based checks
    sql_upper = sql.upper()

    # Check: COUNT query returning >1 row is suspicious
    if "COUNT(" in sql_upper and results.row_count > 1 and "GROUP BY" not in sql_upper:
        issues.append("COUNT query returned multiple rows without GROUP BY")

    # Check: negative revenue
    for row in results.rows[:10]:
        for col_name, val in row.items():
            if isinstance(val, (int, float)):
                if ("revenue" in col_name.lower() or "amount" in col_name.lower() or "total" in col_name.lower()):
                    if val < 0:
                        issues.append(f"Negative value in {col_name}: {val}")

    # Check: null ratio
    if results.rows:
        for col in results.columns:
            null_count = sum(1 for row in results.rows if row.get(col) is None)
            null_ratio = null_count / len(results.rows) if results.rows else 0
            if null_ratio > 0.5:
                issues.append(f"High null ratio in {col}: {null_ratio:.0%}")

    # Check: empty results for non-negation questions
    neg_words = ["don't", "doesn't", "not", "never", "no ", "without"]
    if results.row_count == 0 and not any(w in question.lower() for w in neg_words):
        issues.append("Query returned zero rows for a positive question")

    # LLM-based sanity check
    try:
        sample_rows = str(results.rows[:3]) if results.rows else "No rows"
        null_counts = {}
        if results.rows:
            for col in results.columns:
                null_counts[col] = sum(1 for r in results.rows if r.get(col) is None)

        additional_stats = ""
        if results.rows and results.columns:
            for col in results.columns:
                vals = [r[col] for r in results.rows if isinstance(r.get(col), (int, float))]
                if vals:
                    additional_stats += f"\n- {col}: min={min(vals)}, max={max(vals)}, avg={sum(vals)/len(vals):.2f}"

        messages = [
            {"role": "system", "content": SANITY_CHECK_SYSTEM},
            {"role": "user", "content": SANITY_CHECK_USER.format(
                question=question, sql=sql,
                row_count=results.row_count, columns=results.columns,
                sample_rows=sample_rows, null_counts=null_counts,
                additional_stats=additional_stats,
            )},
        ]
        llm_sanity = llm_client.complete(messages=messages, response_model=SanityResult, provider=provider, model=model)
        if not llm_sanity.is_sane:
            issues.extend(llm_sanity.issues)
    except Exception as e:
        logger.warning(f"LLM sanity check failed: {e}")

    sanity.issues = issues
    sanity.is_sane = len(issues) == 0
    sanity.score = max(0.0, 1.0 - (len(issues) * 0.2))
    sanity.explanation = "; ".join(issues) if issues else "Results appear plausible"

    return sanity


def multi_query_validation(
    question: str,
    original_sql: str,
    schema_extractor: SchemaExtractor,
    llm_client: LLMClient,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> MultiQueryResult:
    """
    Validate by generating and executing an alternative SQL query.

    Asks the LLM to write the same query using a different approach,
    executes both, and compares results.

    Args:
        question: Original natural language question.
        original_sql: The primary generated SQL.
        schema_extractor: SchemaExtractor for context.
        llm_client: LLMClient for alternative generation.
        provider: Optional provider override.
        model: Optional model override.

    Returns:
        MultiQueryResult with agreement score.
    """
    result = MultiQueryResult(query_a=original_sql)

    try:
        schema_context = schema_extractor.extract_schema()
        schema_text = schema_context.to_prompt_context()

        messages = [
            {"role": "system", "content": ALTERNATIVE_QUERY_SYSTEM},
            {"role": "user", "content": ALTERNATIVE_QUERY_USER.format(
                schema_context=schema_text, question=question, original_sql=original_sql,
            )},
        ]
        alt_sql = llm_client.complete(messages=messages, provider=provider, model=model)

        if not alt_sql:
            result.agreement_score = 0.5
            return result

        # Clean the SQL
        alt_sql = alt_sql.strip().strip('`').strip()
        if alt_sql.startswith("```"):
            lines = alt_sql.split("\n")
            alt_sql = "\n".join(l for l in lines if not l.startswith("```"))

        result.query_b = alt_sql

        # Run through guardrails
        guardrails = SQLGuardrails()
        gr = guardrails.check(alt_sql)
        if not gr.passed:
            result.agreement_score = 0.5
            return result

        # Execute both
        results_a = execute_query(original_sql)
        results_b = execute_query(gr.modified_sql or alt_sql)

        if results_a.error or results_b.error:
            result.agreement_score = 0.3
            return result

        # Compare
        if results_a.row_count == results_b.row_count:
            if results_a.rows == results_b.rows:
                result.agreement_score = 1.0
                result.results_match = True
            else:
                result.agreement_score = 0.7
        elif abs(results_a.row_count - results_b.row_count) / max(results_a.row_count, results_b.row_count, 1) <= 0.1:
            result.agreement_score = 0.5
        else:
            result.agreement_score = 0.0

    except Exception as e:
        logger.error(f"Multi-query validation failed: {e}")
        result.agreement_score = 0.5

    return result


def compute_confidence(
    syntax_valid: bool,
    generation_confidence: float,
    back_translation_score: float,
    sanity_result: SanityResult,
    multi_query_result: Optional[MultiQueryResult] = None,
) -> ConfidenceScore:
    """
    Compute weighted confidence score from multiple signals.

    Weights:
    - SQL syntax validity: 0.20
    - Generation confidence (LLM raw): 0.20
    - Back-translation alignment: 0.25
    - Sanity check score: 0.20
    - Multi-query agreement: 0.15

    Args:
        syntax_valid: Whether the SQL passed syntax validation.
        generation_confidence: LLM self-assessed confidence (0-1).
        back_translation_score: Back-translation alignment score (0-1).
        sanity_result: Result from sanity checking.
        multi_query_result: Optional result from multi-query validation.

    Returns:
        ConfidenceScore with overall score, breakdown, and flags.
    """
    breakdown = ConfidenceBreakdown(
        syntax_validity=1.0 if syntax_valid else 0.0,
        generation_confidence=generation_confidence,
        back_translation_alignment=back_translation_score,
        sanity_check_score=sanity_result.score,
        multi_query_agreement=multi_query_result.agreement_score if multi_query_result else 0.5,
    )

    overall = (
        breakdown.syntax_validity * 0.20 +
        breakdown.generation_confidence * 0.20 +
        breakdown.back_translation_alignment * 0.25 +
        breakdown.sanity_check_score * 0.20 +
        breakdown.multi_query_agreement * 0.15
    )

    flags = []
    if not syntax_valid:
        flags.append("SQL syntax validation failed")
    if generation_confidence < 0.5:
        flags.append("Low LLM confidence")
    if back_translation_score < 0.6:
        flags.append("Back-translation misalignment — possible hallucination")
    if sanity_result.score < 0.6:
        flags.append("Sanity check concerns")
    if multi_query_result and multi_query_result.agreement_score < 0.3:
        flags.append("Multi-query disagreement")

    return ConfidenceScore(
        overall=round(overall * 100, 1),
        breakdown=breakdown,
        flags=flags,
    )
