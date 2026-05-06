"""
Safe SQL Executor Module

Executes SQL queries through a read-only MySQL connection with defense-in-depth
protections: read-only user, rollback-only transactions, hard timeouts, and
EXPLAIN plan capture.
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError

from database.connection import get_readonly_session
from config import settings

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """Result of a safe SQL query execution."""
    rows: list[dict[str, Any]] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    row_count: int = 0
    execution_time_ms: float = 0
    explain_plan: Optional[str] = None
    truncated: bool = False
    error: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary."""
        return {
            "rows": self.rows,
            "columns": self.columns,
            "row_count": self.row_count,
            "execution_time_ms": round(self.execution_time_ms, 2),
            "explain_plan": self.explain_plan,
            "truncated": self.truncated,
            "error": self.error,
        }


def execute_query(sql: str, timeout_seconds: Optional[int] = None) -> ExecutionResult:
    """
    Safely execute a SQL query using the read-only database connection.

    Defense layers:
    1. Uses nlquery_readonly MySQL user with only SELECT privilege
    2. Executes in a transaction that always rolls back
    3. Sets session-level read-only transaction mode
    4. Hard timeout via MySQL wait_timeout
    5. Captures EXPLAIN output for transparency

    Args:
        sql: The SQL query to execute (should already be guardrail-checked).
        timeout_seconds: Query timeout override. Defaults to settings.

    Returns:
        ExecutionResult with rows, columns, timing, and EXPLAIN plan.
    """
    timeout = timeout_seconds or settings.query_timeout_seconds
    result = ExecutionResult()

    try:
        with get_readonly_session() as session:
            # Set query timeout at MySQL session level
            session.execute(text(f"SET SESSION MAX_EXECUTION_TIME = {timeout * 1000}"))

            # Capture EXPLAIN plan before executing
            result.explain_plan = _get_explain_plan(session, sql)

            # Execute the actual query
            start_time = time.time()
            query_result = session.execute(text(sql))
            elapsed_ms = (time.time() - start_time) * 1000

            result.execution_time_ms = elapsed_ms

            # Extract column names
            if query_result.keys():
                result.columns = list(query_result.keys())

            # Fetch all rows and convert to list of dicts
            raw_rows = query_result.fetchall()
            result.rows = [dict(zip(result.columns, row)) for row in raw_rows]
            result.row_count = len(result.rows)

            # Check if results were truncated by LIMIT
            if result.row_count == settings.max_rows:
                result.truncated = True

            # Make all values JSON-serializable
            result.rows = _serialize_rows(result.rows)

            logger.info(
                f"Query executed: {result.row_count} rows in {result.execution_time_ms:.0f}ms"
            )

    except OperationalError as e:
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        if "MAX_EXECUTION_TIME" in error_msg or "timed out" in error_msg.lower():
            result.error = f"Query timed out after {timeout} seconds. Try a more specific query."
        else:
            result.error = _friendly_error(error_msg)
        logger.error(f"Query execution error: {result.error}")

    except ProgrammingError as e:
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        result.error = _friendly_error(error_msg)
        logger.error(f"Query programming error: {result.error}")

    except Exception as e:
        result.error = f"Unexpected error: {str(e)}"
        logger.error(f"Unexpected query error: {e}", exc_info=True)

    return result


def execute_query_with_engine(sql: str, engine, timeout_seconds: Optional[int] = None) -> ExecutionResult:
    """
    Execute a SQL query using a dynamically-provided engine.

    Used for user-defined database connections. Applies the same
    safety measures (timeout, serialization) but uses a custom engine.

    Args:
        sql: The SQL query to execute.
        engine: SQLAlchemy Engine for the target database.
        timeout_seconds: Query timeout override.

    Returns:
        ExecutionResult with rows, columns, timing, and EXPLAIN plan.
    """
    timeout = timeout_seconds or settings.query_timeout_seconds
    result = ExecutionResult()

    try:
        with engine.connect() as conn:
            # Set query timeout
            try:
                conn.execute(text(f"SET SESSION MAX_EXECUTION_TIME = {timeout * 1000}"))
            except Exception:
                pass  # Not all MySQL versions support this

            # Capture EXPLAIN plan
            try:
                explain_result = conn.execute(text(f"EXPLAIN {sql}"))
                rows = explain_result.fetchall()
                columns = list(explain_result.keys())
                lines = [" | ".join(columns)]
                lines.append("-" * len(lines[0]))
                for row in rows:
                    lines.append(" | ".join(str(v) for v in row))
                result.explain_plan = "\n".join(lines)
            except Exception:
                pass

            # Execute query
            start_time = time.time()
            query_result = conn.execute(text(sql))
            elapsed_ms = (time.time() - start_time) * 1000
            result.execution_time_ms = elapsed_ms

            if query_result.keys():
                result.columns = list(query_result.keys())

            raw_rows = query_result.fetchall()
            result.rows = [dict(zip(result.columns, row)) for row in raw_rows]
            result.row_count = len(result.rows)

            if result.row_count == settings.max_rows:
                result.truncated = True

            result.rows = _serialize_rows(result.rows)

            logger.info(
                f"Dynamic query executed: {result.row_count} rows in {result.execution_time_ms:.0f}ms"
            )

    except OperationalError as e:
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        if "MAX_EXECUTION_TIME" in error_msg or "timed out" in error_msg.lower():
            result.error = f"Query timed out after {timeout} seconds."
        else:
            result.error = _friendly_error(error_msg)
        logger.error(f"Dynamic query error: {result.error}")

    except ProgrammingError as e:
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        result.error = _friendly_error(error_msg)

    except Exception as e:
        result.error = f"Unexpected error: {str(e)}"
        logger.error(f"Unexpected dynamic query error: {e}", exc_info=True)

    return result


def _get_explain_plan(session: Any, sql: str) -> Optional[str]:
    """
    Capture the EXPLAIN output for a query.

    Args:
        session: SQLAlchemy session.
        sql: The SQL query to explain.

    Returns:
        Formatted EXPLAIN output string, or None on failure.
    """
    try:
        explain_result = session.execute(text(f"EXPLAIN {sql}"))
        rows = explain_result.fetchall()
        columns = list(explain_result.keys())

        lines = [" | ".join(columns)]
        lines.append("-" * len(lines[0]))
        for row in rows:
            lines.append(" | ".join(str(v) for v in row))

        return "\n".join(lines)
    except Exception as e:
        logger.debug(f"EXPLAIN failed (non-critical): {e}")
        return None


def _serialize_rows(rows: list[dict]) -> list[dict]:
    """
    Make all row values JSON-serializable.

    Handles date, datetime, Decimal, bytes, and other non-serializable types.

    Args:
        rows: List of row dictionaries.

    Returns:
        List of row dictionaries with all values JSON-serializable.
    """
    import decimal
    import datetime

    serialized = []
    for row in rows:
        new_row = {}
        for key, value in row.items():
            if isinstance(value, decimal.Decimal):
                new_row[key] = float(value)
            elif isinstance(value, (datetime.datetime, datetime.date)):
                new_row[key] = value.isoformat()
            elif isinstance(value, datetime.timedelta):
                new_row[key] = str(value)
            elif isinstance(value, bytes):
                new_row[key] = value.decode('utf-8', errors='replace')
            elif value is None:
                new_row[key] = None
            else:
                new_row[key] = value
        serialized.append(new_row)
    return serialized


def _friendly_error(raw_error: str) -> str:
    """
    Convert MySQL error messages to user-friendly explanations.

    Args:
        raw_error: Raw MySQL error string.

    Returns:
        User-friendly error message.
    """
    error_map = {
        "1054": "Unknown column referenced. Check that all column names exist in the schema.",
        "1146": "Table doesn't exist. Check the table name in your query.",
        "1064": "SQL syntax error. The query has a formatting issue.",
        "1052": "Ambiguous column name. Specify which table the column belongs to.",
        "1242": "Subquery returned more than 1 row where only 1 was expected.",
        "1292": "Invalid date or datetime value in the query.",
        "1048": "A required column has a NULL value.",
    }

    for code, message in error_map.items():
        if code in raw_error:
            return message

    # Generic fallback
    if len(raw_error) > 200:
        return f"Database error: {raw_error[:200]}..."
    return f"Database error: {raw_error}"
