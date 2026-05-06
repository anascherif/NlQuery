"""
SQL Generator Module

Translates natural language questions into MySQL queries using LLM
with structured output. Includes syntax validation, retry logic,
and ambiguity detection.
"""

import logging
from typing import Optional

import sqlparse
from pydantic import BaseModel, Field

from database.schema_extractor import SchemaContext, SchemaExtractor
from llm.client import LLMClient
from llm.prompts import (
    SQL_GENERATION_SYSTEM,
    SQL_GENERATION_USER,
    AMBIGUITY_RESOLUTION_SYSTEM,
    AMBIGUITY_RESOLUTION_USER,
)

logger = logging.getLogger(__name__)


class SQLGenerationResult(BaseModel):
    """Structured output from the SQL generation LLM call."""
    sql: str = Field(description="The generated MySQL SELECT query")
    explanation: str = Field(description="Plain English explanation of the query")
    confidence_raw: float = Field(
        ge=0.0, le=1.0,
        description="LLM self-assessed confidence in correctness (0.0-1.0)"
    )
    tables_used: list[str] = Field(description="List of table names referenced in the query")
    columns_used: list[str] = Field(description="List of column names referenced in the query")
    ambiguities: list[str] = Field(
        default_factory=list,
        description="List of ambiguities detected in the question"
    )
    clarification_needed: bool = Field(
        default=False,
        description="Whether the question is too ambiguous to answer confidently"
    )


class ClarificationOption(BaseModel):
    """A single interpretation of an ambiguous question."""
    description: str = Field(description="What this interpretation means")
    example_sql: str = Field(description="Example SQL for this interpretation")


class ClarificationRequest(BaseModel):
    """Response when the question is ambiguous and needs clarification."""
    original_question: str = Field(description="The original user question")
    ambiguities: list[str] = Field(description="What makes the question ambiguous")
    options: list[ClarificationOption] = Field(
        description="Possible interpretations with example SQL"
    )


def validate_sql_syntax(sql: str) -> tuple[bool, Optional[str]]:
    """
    Validate SQL syntax using sqlparse.
    
    Args:
        sql: SQL query string to validate.
    
    Returns:
        Tuple of (is_valid, error_message).
    """
    try:
        parsed = sqlparse.parse(sql)
        if not parsed:
            return False, "Empty or unparseable SQL"

        # Check that we got exactly one statement
        statements = [s for s in parsed if str(s).strip()]
        if len(statements) != 1:
            return False, f"Expected 1 statement, got {len(statements)}"

        stmt = statements[0]
        stmt_type = stmt.get_type()

        # Must be a SELECT (or None for complex queries sqlparse can't type)
        if stmt_type and stmt_type.upper() not in ("SELECT", "UNKNOWN", None):
            return False, f"Expected SELECT, got {stmt_type}"

        return True, None

    except Exception as e:
        return False, f"SQL parse error: {str(e)}"


def generate_sql(
    question: str,
    schema_extractor: SchemaExtractor,
    llm_client: LLMClient,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> SQLGenerationResult:
    """
    Generate a MySQL query from a natural language question.
    
    Uses embedding-based schema filtering to include only relevant tables,
    builds a context-rich prompt with few-shot examples, and validates
    the generated SQL syntax. Retries once on syntax failure.
    
    Args:
        question: Natural language question from the user.
        schema_extractor: SchemaExtractor instance for the target database.
        llm_client: LLMClient instance for LLM calls.
        provider: Optional LLM provider override.
        model: Optional LLM model override.
    
    Returns:
        SQLGenerationResult with the generated SQL and metadata.
    """
    # Step 1: Filter relevant tables
    relevant_tables = schema_extractor.filter_relevant_tables(question)
    schema_context = schema_extractor.extract_schema()
    schema_text = schema_context.to_prompt_context(table_names=relevant_tables)

    logger.info(f"Generating SQL for: '{question}' using tables: {relevant_tables}")

    # Step 2: Build the prompt
    user_prompt = SQL_GENERATION_USER.format(
        schema_context=schema_text,
        question=question,
    )

    messages = [
        {"role": "system", "content": SQL_GENERATION_SYSTEM},
        {"role": "user", "content": user_prompt},
    ]

    # Step 3: Call LLM with structured output
    result = llm_client.complete(
        messages=messages,
        response_model=SQLGenerationResult,
        provider=provider,
        model=model,
    )

    # Step 4: Validate SQL syntax
    is_valid, error_msg = validate_sql_syntax(result.sql)

    if not is_valid:
        logger.warning(f"Generated SQL has syntax issues: {error_msg}. Retrying...")

        # Retry with error feedback
        retry_messages = messages + [
            {"role": "assistant", "content": result.sql},
            {
                "role": "user",
                "content": (
                    f"The SQL you generated has a syntax error: {error_msg}\n"
                    "Please fix the query and return valid MySQL syntax."
                ),
            },
        ]

        result = llm_client.complete(
            messages=retry_messages,
            response_model=SQLGenerationResult,
            provider=provider,
            model=model,
        )

        # Re-validate
        is_valid, error_msg = validate_sql_syntax(result.sql)
        if not is_valid:
            logger.error(f"SQL still invalid after retry: {error_msg}")
            # Return anyway; guardrails will catch issues downstream

    logger.info(
        f"SQL generated: confidence={result.confidence_raw}, "
        f"tables={result.tables_used}, clarification_needed={result.clarification_needed}"
    )

    return result


def resolve_ambiguity(
    question: str,
    schema_extractor: SchemaExtractor,
    llm_client: LLMClient,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> ClarificationRequest:
    """
    Generate clarification options for an ambiguous question.
    
    Args:
        question: The ambiguous natural language question.
        schema_extractor: SchemaExtractor for schema context.
        llm_client: LLMClient for LLM calls.
        provider: Optional LLM provider override.
        model: Optional LLM model override.
    
    Returns:
        ClarificationRequest with possible interpretations.
    """
    schema_context = schema_extractor.extract_schema()
    schema_text = schema_context.to_prompt_context()

    messages = [
        {"role": "system", "content": AMBIGUITY_RESOLUTION_SYSTEM},
        {
            "role": "user",
            "content": AMBIGUITY_RESOLUTION_USER.format(
                schema_context=schema_text,
                question=question,
            ),
        },
    ]

    result = llm_client.complete(
        messages=messages,
        response_model=ClarificationRequest,
        provider=provider,
        model=model,
    )

    # Ensure the original question is set
    result.original_question = question

    return result
