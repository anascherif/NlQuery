"""
SQL Guardrails Module

Safety middleware applied to every SQL query before execution.

The guardrails are deterministic and never trust the LLM. Every query goes
through the same ordered set of rules:

  1. Comment handling      executable comments (/*! */, /*+ */) are blocked,
                           ordinary comments are stripped (string-aware)
  2. DDL block             CREATE / ALTER / DROP / TRUNCATE / RENAME
  3. DML block             INSERT / UPDATE / DELETE / MERGE / REPLACE
  4. Single statement      stacked queries are rejected
  5. Dangerous functions   LOAD_FILE, SLEEP, BENCHMARK, GET_LOCK, UPDATEXML ...
  6. Subquery depth        at most 3 nested SELECT levels
  7. Read-only statement   the statement must be a SELECT (or WITH ... SELECT)
  8. INTO / locking        SELECT ... INTO, FOR UPDATE, LOCK IN SHARE MODE
  9. Variables             user and system variables (@x, @@global.x)
 10. Restricted tables     system schemas, NLQuery's own tables, and (when a
                           table allowlist is supplied) any unknown table
 11. Row limit             LIMIT is added when missing and capped when larger
                           than MAX_ROWS

What runs is always exactly the cleaned SQL these rules checked.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

import sqlglot
import sqlparse
from sqlalchemy import text
from sqlglot import exp
from sqlparse import tokens as T

from database.connection import get_app_session

logger = logging.getLogger(__name__)

# Hard ceiling on the size of SQL we are willing to analyse.
MAX_SQL_LENGTH = 10_000

# MySQL schemas that expose server internals, other sessions or credentials.
SYSTEM_SCHEMAS = frozenset({"information_schema", "mysql", "performance_schema", "sys"})

# NLQuery's own bookkeeping tables. They hold other sessions' questions and
# encrypted connection credentials, so generated SQL must never read them.
SYSTEM_TABLES = frozenset({
    "query_history",
    "query_feedback",
    "guardrail_log",
    "few_shot_candidates",
    "database_connections",
})


@dataclass
class GuardrailResult:
    """Result of a guardrail check on a SQL query."""
    passed: bool
    modified_sql: Optional[str] = None
    warnings: list[str] = field(default_factory=list)
    blocked_reason: Optional[str] = None
    rules_applied: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "passed": self.passed,
            "modified_sql": self.modified_sql,
            "warnings": self.warnings,
            "blocked_reason": self.blocked_reason,
            "rules_applied": self.rules_applied,
        }


DANGEROUS_FUNCTIONS = [
    # File system access
    r"\bLOAD_FILE\b", r"\bINTO\s+OUTFILE\b", r"\bINTO\s+DUMPFILE\b", r"\bLOAD\s+DATA\b",
    # Time-based / resource exhaustion
    r"\bSLEEP\b", r"\bBENCHMARK\b",
    # Named locks (can block other sessions)
    r"\bGET_LOCK\b", r"\bRELEASE_LOCK\b", r"\bRELEASE_ALL_LOCKS\b",
    r"\bIS_FREE_LOCK\b", r"\bIS_USED_LOCK\b",
    # Error-based exfiltration helpers
    r"\bUPDATEXML\b", r"\bEXTRACTVALUE\b",
    # Replication waits (can hang a connection)
    r"\bMASTER_POS_WAIT\b", r"\bSOURCE_POS_WAIT\b",
    r"\bWAIT_FOR_EXECUTED_GTID_SET\b", r"\bWAIT_UNTIL_SQL_THREAD_AFTER_GTIDS\b",
    # UDF command execution (MySQL UDFs and the MSSQL classic)
    r"\bsys_exec\b", r"\bsys_eval\b", r"\bxp_cmdshell\b",
]

_LOCKING_CLAUSE = re.compile(
    r"\bFOR\s+(UPDATE|SHARE)\b|\bLOCK\s+IN\s+SHARE\s+MODE\b", re.IGNORECASE
)


def _is_string(token) -> bool:
    return token.ttype is not None and token.ttype in T.Literal.String


def _is_comment(token) -> bool:
    return token.ttype is not None and token.ttype in T.Comment


class SQLGuardrails:
    """Safety layer for SQL queries. Every query MUST pass through check()."""

    def __init__(self, max_rows: Optional[int] = None, log_blocked: bool = True):
        self._max_rows = max_rows
        self._log_enabled = log_blocked

    @property
    def max_rows(self) -> int:
        if self._max_rows:
            return self._max_rows
        from config import settings
        return settings.max_rows or 1000

    def check(
        self,
        sql_query: str,
        allowed_tables: Optional[Iterable[str]] = None,
        database_name: Optional[str] = None,
    ) -> GuardrailResult:
        """
        Run all guardrail rules against a SQL query.

        Args:
            sql_query: The SQL to check.
            allowed_tables: Optional allowlist of table names the query may read
                (the tables of the target database). When given, any other
                table reference is blocked.
            database_name: Name of the target database. A table qualified with
                any other database name is blocked.

        Returns:
            GuardrailResult. When passed is True, modified_sql is the exact SQL
            to execute.
        """
        sql_query = sql_query or ""
        result = GuardrailResult(passed=True, modified_sql=sql_query)

        if not sql_query.strip():
            return self._block(result, sql_query, "empty_query", "The query is empty.")
        if len(sql_query) > MAX_SQL_LENGTH:
            return self._block(
                result, sql_query, "query_too_long",
                f"The query is too long (max {MAX_SQL_LENGTH} characters).",
            )

        # Executable comments are code to MySQL, so they are blocked, not stripped.
        if self._has_executable_comment(sql_query):
            return self._block(
                result, sql_query, "executable_comment",
                "MySQL executable comments and optimizer hints are not permitted.",
            )

        sql_clean = self._strip_comments(sql_query, result)
        result.modified_sql = sql_clean
        if not sql_clean.strip(";").strip():
            return self._block(result, sql_query, "empty_query", "The query is empty.")

        masked = self._mask_strings(sql_clean)

        checks = [
            lambda: self._check_ddl(sql_clean, result),
            lambda: self._check_dml(sql_clean, result),
            lambda: self._check_multi_stmt(sql_clean, result),
            lambda: self._check_dangerous(sql_clean, result),
            lambda: self._check_depth(sql_clean, result),
            lambda: self._check_read_only(sql_clean, result),
            lambda: self._check_into_and_locking(masked, result),
            lambda: self._check_variables(masked, result),
            lambda: self._check_tables(sql_clean, masked, result, allowed_tables, database_name),
            lambda: self._apply_row_limit(sql_clean, result),
        ]
        for check_fn in checks:
            if not check_fn():
                self._log_blocked(sql_query, result.rules_applied[-1], result.blocked_reason or "blocked")
                return result
        return result

    # ── Helpers ─────────────────────────────────────────────

    def _block(self, result: GuardrailResult, original: str, rule: str, reason: str) -> GuardrailResult:
        self._fail(result, rule, reason)
        self._log_blocked(original, rule, reason)
        return result

    @staticmethod
    def _fail(result: GuardrailResult, rule: str, reason: str) -> bool:
        result.passed = False
        result.blocked_reason = reason
        result.rules_applied.append(rule)
        return False

    @staticmethod
    def _tokens(sql: str):
        for stmt in sqlparse.parse(sql):
            yield from stmt.flatten()

    def _has_executable_comment(self, sql: str) -> bool:
        for tok in self._tokens(sql):
            if _is_comment(tok) and re.match(r"/\*\s*[!+]", tok.value):
                return True
        # Unterminated or oddly tokenised variants: be conservative.
        masked = self._mask_strings(sql, keep_comments=True)
        return bool(re.search(r"/\*\s*[!+]", masked))

    def _strip_comments(self, sql: str, result: GuardrailResult) -> str:
        """Rule 7: Remove all SQL comments, without touching string literals."""
        parts: list[str] = []
        removed = False
        for tok in self._tokens(sql):
            if _is_comment(tok):
                removed = True
                # Keep a separator so tokens on either side never merge.
                single_line = tok.value.startswith(("--", "#"))
                parts.append("\n" if single_line else " ")
            else:
                parts.append(tok.value)
        cleaned = "".join(parts).strip()
        if removed:
            result.rules_applied.append("comment_strip")
            result.warnings.append("SQL comments were removed for safety.")
        return cleaned

    def _mask_strings(self, sql: str, keep_comments: bool = False) -> str:
        """Return the SQL with every string literal replaced by ''."""
        parts: list[str] = []
        for tok in self._tokens(sql):
            if _is_string(tok):
                parts.append("''")
            elif _is_comment(tok) and not keep_comments:
                parts.append(" ")
            else:
                parts.append(tok.value)
        return "".join(parts)

    # ── Rules ───────────────────────────────────────────────

    def _check_ddl(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 1: Block DDL (CREATE/ALTER/DROP/TRUNCATE/RENAME)."""
        for stmt in sqlparse.parse(sql):
            if stmt.get_type() and stmt.get_type().upper() in ("CREATE", "ALTER", "DROP", "TRUNCATE"):
                return self._fail(result, "ddl_block", "DDL operations are not permitted.")
            for token in stmt.flatten():
                if token.ttype is T.DDL:
                    return self._fail(result, "ddl_block", "DDL operations are not permitted.")
        if re.search(r'\b(CREATE|ALTER|DROP|TRUNCATE|RENAME)\b', sql, re.IGNORECASE):
            return self._fail(result, "ddl_block", "DDL operations are not permitted.")
        return True

    def _check_dml(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 2: Block DML writes (INSERT/UPDATE/DELETE/MERGE/REPLACE)."""
        for stmt in sqlparse.parse(sql):
            if stmt.get_type() and stmt.get_type().upper() in ("INSERT", "UPDATE", "DELETE", "MERGE", "REPLACE"):
                return self._fail(result, "dml_block", "Write operations are not permitted.")
        if re.search(
            r'\b(INSERT\s+INTO|UPDATE\s+\S+\s+SET|DELETE\s+FROM|MERGE\s+INTO|REPLACE\s+INTO)\b',
            sql, re.IGNORECASE,
        ):
            return self._fail(result, "dml_block", "Write operations are not permitted.")
        return True

    def _check_multi_stmt(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 3: Reject multiple statements (SQL injection vector)."""
        statements = [s for s in sqlparse.parse(sql) if str(s).strip().strip(";").strip()]
        if len(statements) > 1:
            return self._fail(result, "multiple_statements", "Multiple statements are not permitted.")
        return True

    def _check_dangerous(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 4: Block dangerous MySQL functions."""
        for pattern in DANGEROUS_FUNCTIONS:
            match = re.search(pattern, sql, re.IGNORECASE)
            if match:
                return self._fail(
                    result, "dangerous_function",
                    f"Dangerous function detected: {match.group(0).strip()}",
                )
        return True

    def _check_depth(self, sql: str, result: GuardrailResult, max_depth: int = 3) -> bool:
        """Rule 5: Limit subquery nesting depth."""
        depth = 0
        max_found = 0
        sql_upper = self._mask_strings(sql).upper()
        for i, ch in enumerate(sql_upper):
            if ch == '(':
                depth += 1
                rest = sql_upper[i + 1:].lstrip()
                if rest.startswith('SELECT') or rest.startswith('WITH'):
                    max_found = max(max_found, depth)
            elif ch == ')':
                depth = max(0, depth - 1)
        if max_found > max_depth:
            return self._fail(
                result, "subquery_depth",
                f"Query complexity too high (max {max_depth} subquery levels).",
            )
        return True

    def _check_read_only(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 8: Only a single SELECT (or WITH ... SELECT) statement may run.

        This is an allowlist: SET, CALL, HANDLER, TABLE, VALUES, SHOW, DO,
        GRANT, KILL, LOCK and anything else are refused.
        """
        first = None
        for tok in self._tokens(sql):
            if tok.is_whitespace or (tok.ttype is T.Punctuation and tok.value == "("):
                continue
            first = tok
            break
        keyword = first.normalized.upper() if first is not None else ""
        if keyword not in ("SELECT", "WITH"):
            return self._fail(result, "read_only_statement", "Only SELECT queries are permitted.")

        try:
            tree = sqlglot.parse_one(sql.rstrip().rstrip(";"), read="mysql")
        except Exception:
            return self._fail(
                result, "read_only_statement",
                "The query could not be parsed safely, so it was not run.",
            )
        if not isinstance(tree, exp.Query):
            return self._fail(result, "read_only_statement", "Only SELECT queries are permitted.")
        return True

    def _check_into_and_locking(self, masked: str, result: GuardrailResult) -> bool:
        """Rule 9: Block SELECT ... INTO (files or variables) and row locks."""
        if re.search(r"\bINTO\b", masked, re.IGNORECASE):
            return self._fail(result, "into_clause", "SELECT ... INTO is not permitted.")
        if _LOCKING_CLAUSE.search(masked):
            return self._fail(
                result, "locking_clause", "Locking reads (FOR UPDATE / FOR SHARE) are not permitted."
            )
        return True

    def _check_variables(self, masked: str, result: GuardrailResult) -> bool:
        """Rule 10: Block user and system variables (@x, @@version, @x := ...)."""
        # Backtick-quoted identifiers may legally contain @; ignore them.
        without_idents = re.sub(r"`[^`]*`", "``", masked)
        if "@" in without_idents:
            return self._fail(result, "variable_use", "User and system variables are not permitted.")
        return True

    def _check_tables(
        self,
        sql: str,
        masked: str,
        result: GuardrailResult,
        allowed_tables: Optional[Iterable[str]],
        database_name: Optional[str],
    ) -> bool:
        """Rule 11: Block system schemas, NLQuery tables and unknown tables."""
        lowered = masked.lower()
        for schema in sorted(SYSTEM_SCHEMAS):
            if re.search(rf"(?<![\w$]){schema}(?![\w$])", lowered):
                return self._fail(
                    result, "restricted_table", f"Access to the {schema} schema is not permitted."
                )

        try:
            tree = sqlglot.parse_one(sql.rstrip().rstrip(";"), read="mysql")
        except Exception:
            return self._fail(
                result, "restricted_table",
                "The query could not be parsed safely, so it was not run.",
            )

        cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
        allowed = {t.lower() for t in allowed_tables} if allowed_tables is not None else None
        db_name = database_name.lower() if database_name else None

        for table in tree.find_all(exp.Table):
            name = (table.name or "").lower()
            db = (table.db or "").lower()
            if not name:
                continue
            if db and db in SYSTEM_SCHEMAS:
                return self._fail(result, "restricted_table", f"Access to the {db} schema is not permitted.")
            if db and db != db_name:
                return self._fail(
                    result, "restricted_table", "Queries may only read tables of the selected database."
                )
            if name in SYSTEM_TABLES:
                return self._fail(
                    result, "restricted_table",
                    f"The table '{name}' is internal to NLQuery and cannot be queried.",
                )
            if name in cte_names and not db:
                continue
            if allowed is not None and name not in allowed:
                return self._fail(
                    result, "restricted_table",
                    f"Unknown table '{name}'. Only tables of the selected database can be queried.",
                )
        return True

    def _apply_row_limit(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 6: Add a LIMIT when missing; cap an explicit LIMIT at MAX_ROWS."""
        limit = self.max_rows
        sql = sql.rstrip().rstrip(";").rstrip()
        flat = list(sqlparse.parse(sql)[0].flatten())

        depth = 0
        limit_index = None
        for i, tok in enumerate(flat):
            if tok.ttype is T.Punctuation and tok.value == "(":
                depth += 1
            elif tok.ttype is T.Punctuation and tok.value == ")":
                depth = max(0, depth - 1)
            elif depth == 0 and tok.ttype in T.Keyword and tok.normalized.upper() == "LIMIT":
                limit_index = i

        if limit_index is None:
            result.modified_sql = f"{sql}\nLIMIT {limit}"
            result.warnings.append(f"Row limit of {limit} automatically applied.")
            result.rules_applied.append("auto_limit")
            return True

        # Accept "LIMIT n", "LIMIT offset, n" or "LIMIT n OFFSET m" only.
        numbers: list[int] = []
        separator: Optional[str] = None
        for j in range(limit_index + 1, len(flat)):
            tok = flat[j]
            if tok.is_whitespace:
                continue
            if tok.ttype in T.Literal.Number.Integer:
                numbers.append(j)
            elif tok.ttype is T.Punctuation and tok.value == "," and separator is None:
                separator = ","
            elif tok.ttype in T.Keyword and tok.normalized.upper() == "OFFSET" and separator is None:
                separator = "OFFSET"
            else:
                return self._fail(result, "row_cap", "LIMIT must be a plain number.")
        if not numbers or len(numbers) > 2 or (len(numbers) == 2) != (separator is not None):
            return self._fail(result, "row_cap", "LIMIT must be a plain number.")

        count_index = numbers[1] if separator == "," else numbers[0]
        if int(flat[count_index].value) > limit:
            flat[count_index].value = str(limit)
            result.warnings.append(f"Row limit capped at {limit}.")
            result.rules_applied.append("row_cap")

        result.modified_sql = "".join(t.value for t in flat).strip()
        return True

    def _log_blocked(self, original_sql: str, rule: str, reason: str) -> None:
        """Log a blocked query to guardrail_log table."""
        logger.warning(f"Guardrail blocked: rule={rule}, reason={reason}")
        if not self._log_enabled:
            return
        try:
            with get_app_session() as session:
                session.execute(
                    text(
                        "INSERT INTO guardrail_log (original_sql, rule_triggered, reason) "
                        "VALUES (:sql, :rule, :reason)"
                    ),
                    {"sql": original_sql[:4000], "rule": rule, "reason": reason[:1000]},
                )
        except Exception as e:
            logger.error(f"Failed to log guardrail block: {e}")
