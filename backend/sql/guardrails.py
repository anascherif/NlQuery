"""
SQL Guardrails Module

Safety middleware applied to every SQL query before execution.
Implements DDL/DML blocking, injection detection, complexity limits,
and automatic safety modifications.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

import sqlparse
from sqlparse.tokens import DDL
from sqlalchemy import text

from database.connection import get_app_session

logger = logging.getLogger(__name__)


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
    r"\bLOAD_FILE\b", r"\bINTO\s+OUTFILE\b", r"\bINTO\s+DUMPFILE\b",
    r"\bSLEEP\b", r"\bBENCHMARK\b", r"\bGET_LOCK\b",
    r"\bsys_exec\b", r"\bxp_cmdshell\b", r"\bLOAD\s+DATA\b",
]


class SQLGuardrails:
    """Safety layer for SQL queries. Every query MUST pass through check()."""

    def check(self, sql_query: str) -> GuardrailResult:
        """Run all guardrail rules against a SQL query."""
        result = GuardrailResult(passed=True, modified_sql=sql_query)

        sql_clean = self._strip_comments(sql_query, result)
        result.modified_sql = sql_clean

        checks = [
            (self._check_ddl, "ddl_block"),
            (self._check_dml, "dml_block"),
            (self._check_multi_stmt, "multiple_statements"),
            (self._check_dangerous, "dangerous_function"),
            (self._check_depth, "subquery_depth"),
        ]
        for check_fn, rule_name in checks:
            if not check_fn(sql_clean, result):
                self._log_blocked(sql_query, rule_name, result.blocked_reason or rule_name)
                return result

        self._auto_limit(sql_clean, result)
        return result

    def _strip_comments(self, sql: str, result: GuardrailResult) -> str:
        """Rule 7: Remove all SQL comments."""
        cleaned = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)
        cleaned = re.sub(r'--[^\n]*', '', cleaned)
        cleaned = re.sub(r'#[^\n]*', '', cleaned)
        cleaned = cleaned.strip()
        if cleaned != sql.strip():
            result.rules_applied.append("comment_strip")
            result.warnings.append("SQL comments were removed for safety.")
        return cleaned

    def _check_ddl(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 1: Block DDL (CREATE/ALTER/DROP/TRUNCATE)."""
        parsed = sqlparse.parse(sql)
        for stmt in parsed:
            if stmt.get_type() and stmt.get_type().upper() in ("CREATE", "ALTER", "DROP", "TRUNCATE"):
                result.passed = False
                result.blocked_reason = "DDL operations are not permitted."
                result.rules_applied.append("ddl_block")
                return False
            for token in stmt.flatten():
                if token.ttype is DDL:
                    result.passed = False
                    result.blocked_reason = "DDL operations are not permitted."
                    result.rules_applied.append("ddl_block")
                    return False
        if re.search(r'\b(CREATE|ALTER|DROP|TRUNCATE)\b', sql, re.IGNORECASE):
            result.passed = False
            result.blocked_reason = "DDL operations are not permitted."
            result.rules_applied.append("ddl_block")
            return False
        return True

    def _check_dml(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 2: Block DML writes (INSERT/UPDATE/DELETE/MERGE/REPLACE)."""
        parsed = sqlparse.parse(sql)
        for stmt in parsed:
            if stmt.get_type() and stmt.get_type().upper() in ("INSERT", "UPDATE", "DELETE", "MERGE", "REPLACE"):
                result.passed = False
                result.blocked_reason = "Write operations are not permitted."
                result.rules_applied.append("dml_block")
                return False
        if re.search(r'\b(INSERT\s+INTO|UPDATE\s+\S+\s+SET|DELETE\s+FROM|MERGE\s+INTO|REPLACE\s+INTO)\b', sql, re.IGNORECASE):
            result.passed = False
            result.blocked_reason = "Write operations are not permitted."
            result.rules_applied.append("dml_block")
            return False
        return True

    def _check_multi_stmt(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 3: Reject multiple statements (SQL injection vector)."""
        statements = [s for s in sqlparse.parse(sql) if str(s).strip()]
        if len(statements) > 1:
            result.passed = False
            result.blocked_reason = "Multiple statements are not permitted."
            result.rules_applied.append("multiple_statements")
            return False
        return True

    def _check_dangerous(self, sql: str, result: GuardrailResult) -> bool:
        """Rule 4: Block dangerous MySQL functions."""
        for pattern in DANGEROUS_FUNCTIONS:
            match = re.search(pattern, sql, re.IGNORECASE)
            if match:
                result.passed = False
                result.blocked_reason = f"Dangerous function detected: {match.group(0).strip()}"
                result.rules_applied.append("dangerous_function")
                return False
        return True

    def _check_depth(self, sql: str, result: GuardrailResult, max_depth: int = 3) -> bool:
        """Rule 5: Limit subquery nesting depth."""
        depth = 0
        max_found = 0
        sql_upper = sql.upper()
        i = 0
        while i < len(sql_upper):
            if sql_upper[i] == '(':
                depth += 1
                rest = sql_upper[i+1:].lstrip()
                if rest.startswith('SELECT'):
                    max_found = max(max_found, depth)
            elif sql_upper[i] == ')':
                depth = max(0, depth - 1)
            i += 1
        if max_found > max_depth:
            result.passed = False
            result.blocked_reason = f"Query complexity too high (max {max_depth} subquery levels)."
            result.rules_applied.append("subquery_depth")
            return False
        return True

    def _auto_limit(self, sql: str, result: GuardrailResult) -> None:
        """Rule 6: Auto-inject LIMIT if not present."""
        from config import settings
        limit = settings.max_rows or 1000
        if re.search(r'\bLIMIT\b', sql, re.IGNORECASE):
            return
        sql_clean = sql.rstrip().rstrip(';')
        result.modified_sql = f"{sql_clean} LIMIT {limit};"
        result.warnings.append(f"Row limit of {limit} automatically applied.")
        result.rules_applied.append("auto_limit")

    def _log_blocked(self, original_sql: str, rule: str, reason: str) -> None:
        """Log a blocked query to guardrail_log table."""
        try:
            with get_app_session() as session:
                session.execute(
                    text("INSERT INTO guardrail_log (original_sql, rule_triggered, reason) VALUES (:sql, :rule, :reason)"),
                    {"sql": original_sql[:4000], "rule": rule, "reason": reason},
                )
            logger.warning(f"Guardrail blocked: rule={rule}, reason={reason}")
        except Exception as e:
            logger.error(f"Failed to log guardrail block: {e}")
