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

import pymysql
from sqlalchemy.exc import DBAPIError

from config import settings
from database.connection import readonly_engine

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


def execute_query(sql: str, timeout_seconds: Optional[int] = None, engine=None) -> ExecutionResult:
    """
    Safely execute a guardrail-checked SQL query.

    Defense layers:
    1. Uses a read-only MySQL account (nlquery_readonly by default, or the
       user's own connection) whose session is set to READ ONLY on connect
    2. Runs inside START TRANSACTION READ ONLY and always rolls back
    3. Hard per-statement timeout via MAX_EXECUTION_TIME
    4. Never materialises more than MAX_ROWS + 1 rows in memory
    5. Captures EXPLAIN output for transparency

    Args:
        sql: The SQL query to execute (must already be guardrail-checked).
        timeout_seconds: Query timeout override. Defaults to settings.
        engine: Optional SQLAlchemy engine for a user-defined connection.
            Defaults to the built-in read-only engine.

    Returns:
        ExecutionResult with rows, columns, timing, and EXPLAIN plan.
    """
    timeout = int(timeout_seconds or settings.query_timeout_seconds)
    max_rows = settings.max_rows or 1000
    result = ExecutionResult()
    target_engine = engine if engine is not None else readonly_engine

    try:
        with target_engine.connect() as conn:
            try:
                # MAX_EXECUTION_TIME applies to read-only SELECT statements (MySQL 5.7.8+)
                conn.exec_driver_sql(f"SET SESSION MAX_EXECUTION_TIME = {timeout * 1000}")
            except Exception:
                logger.debug("MAX_EXECUTION_TIME not supported by this server")

            conn.exec_driver_sql("START TRANSACTION READ ONLY")
            try:
                result.explain_plan = _get_explain_plan(conn, sql)

                start_time = time.perf_counter()
                columns, raw_rows = _run_raw(conn, sql, max_rows + 1)
                result.execution_time_ms = (time.perf_counter() - start_time) * 1000

                if len(raw_rows) > max_rows:
                    raw_rows = raw_rows[:max_rows]
                    result.truncated = True
                result.columns = columns
                result.rows = [dict(zip(columns, row, strict=False)) for row in raw_rows]
                result.row_count = len(result.rows)
                if result.row_count == max_rows:
                    result.truncated = True
            finally:
                # Defense-in-depth: nothing a query does is ever committed.
                conn.rollback()

            result.rows = _serialize_rows(result.rows)
            logger.info(
                f"Query executed: {result.row_count} rows in {result.execution_time_ms:.0f}ms"
            )

    except (DBAPIError, pymysql.err.MySQLError) as e:
        error_msg = str(getattr(e, "orig", None) or e)
        if "3024" in error_msg or "maximum statement execution time" in error_msg.lower():
            result.error = f"Query timed out after {timeout} seconds. Try a more specific question."
        else:
            result.error = _friendly_error(error_msg)
        logger.error(f"Query execution error: {error_msg[:500]}")

    except Exception as e:
        result.error = "The query could not be executed."
        logger.error(f"Unexpected query error: {e}", exc_info=True)

    return result


def execute_query_with_engine(sql: str, engine, timeout_seconds: Optional[int] = None) -> ExecutionResult:
    """Execute a guardrail-checked query on a user-defined connection.

    Kept for backwards compatibility; applies exactly the same protections
    as execute_query (read-only transaction, timeout, row cap).
    """
    return execute_query(sql, timeout_seconds=timeout_seconds, engine=engine)


def _run_raw(conn: Any, sql: str, max_rows: int) -> tuple[list[str], list[tuple]]:
    """
    Run SQL on the raw DB-API cursor with NO parameter processing.

    SQLAlchemy's text() treats ':name' as a bind parameter and the driver
    treats '%' as a format marker when parameters are passed, which broke
    valid queries such as LIKE '%e%' or '10:30:00'. Guardrail-checked SQL is
    sent to the server exactly as it was checked.
    """
    cursor = conn.connection.dbapi_connection.cursor()
    try:
        cursor.execute(sql)
        if cursor.description is None:
            return [], []
        columns = [col[0] for col in cursor.description]
        rows = list(cursor.fetchmany(max_rows))
        return columns, rows
    finally:
        cursor.close()


def _get_explain_plan(conn: Any, sql: str) -> Optional[str]:
    """
    Capture the EXPLAIN output for a query.

    Args:
        conn: SQLAlchemy connection.
        sql: The guardrail-checked SQL query to explain.

    Returns:
        Formatted EXPLAIN output string, or None on failure.
    """
    try:
        columns, rows = _run_raw(conn, f"EXPLAIN {sql}", 200)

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
    import datetime
    import decimal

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
        "1142": "The read-only account is not allowed to read that table.",
        "1143": "The read-only account is not allowed to read that column.",
        "1792": "Write operations are not allowed in a read-only transaction.",
        "3024": "Query timed out. Try a more specific question.",
    }

    for code, message in error_map.items():
        if code in raw_error:
            return message

    # Generic fallback: never echo raw driver errors (they can include SQL,
    # host names or parameters). Details stay in the server log.
    return "The database rejected the query. Try rephrasing the question."
