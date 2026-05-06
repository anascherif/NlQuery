"""
Guardrail Tests

Tests for all 7 guardrail rules to ensure safety middleware
blocks dangerous queries and properly modifies safe ones.
"""

import sys
import os
from unittest.mock import patch, MagicMock

# Mock the database connection before importing guardrails
with patch.dict(os.environ, {
    "MYSQL_HOST": "localhost",
    "MYSQL_PASSWORD": "test",
    "MYSQL_READONLY_PASSWORD": "test",
}):
    # Mock the get_app_session to avoid real DB calls in tests
    mock_session = MagicMock()
    mock_session.__enter__ = MagicMock(return_value=MagicMock())
    mock_session.__exit__ = MagicMock(return_value=False)

    with patch("database.connection.get_app_session", return_value=mock_session):
        from sql.guardrails import SQLGuardrails


guardrails = SQLGuardrails()


class TestRule1DDLBlock:
    """Rule 1: DDL operations must be blocked."""

    def test_create_table_blocked(self):
        """CREATE TABLE must be blocked."""
        result = guardrails.check("CREATE TABLE users (id INT)")
        assert not result.passed
        assert "DDL" in result.blocked_reason

    def test_alter_table_blocked(self):
        """ALTER TABLE must be blocked."""
        result = guardrails.check("ALTER TABLE customers ADD COLUMN age INT")
        assert not result.passed
        assert "DDL" in result.blocked_reason

    def test_drop_table_blocked(self):
        """DROP TABLE must be blocked."""
        result = guardrails.check("DROP TABLE customers")
        assert not result.passed
        assert "DDL" in result.blocked_reason

    def test_truncate_table_blocked(self):
        """TRUNCATE TABLE must be blocked."""
        result = guardrails.check("TRUNCATE TABLE orders")
        assert not result.passed
        assert "DDL" in result.blocked_reason


class TestRule2DMLBlock:
    """Rule 2: Write DML operations must be blocked."""

    def test_insert_blocked(self):
        """INSERT must be blocked."""
        result = guardrails.check("INSERT INTO customers VALUES (1, 'test')")
        assert not result.passed
        assert "Write" in result.blocked_reason

    def test_update_blocked(self):
        """UPDATE must be blocked."""
        result = guardrails.check("UPDATE customers SET name = 'hacked' WHERE id = 1")
        assert not result.passed
        assert "Write" in result.blocked_reason

    def test_delete_blocked(self):
        """DELETE must be blocked."""
        result = guardrails.check("DELETE FROM customers WHERE id = 1")
        assert not result.passed
        assert "Write" in result.blocked_reason

    def test_replace_blocked(self):
        """REPLACE INTO must be blocked."""
        result = guardrails.check("REPLACE INTO customers VALUES (1, 'test')")
        assert not result.passed
        assert "Write" in result.blocked_reason


class TestRule3MultipleStatements:
    """Rule 3: Multiple statements must be rejected."""

    def test_two_statements_blocked(self):
        """Two semicolon-separated statements must be blocked."""
        result = guardrails.check("SELECT 1; SELECT 2")
        assert not result.passed
        assert "Multiple" in result.blocked_reason

    def test_injection_attempt_blocked(self):
        """SQL injection via multiple statements must be blocked."""
        result = guardrails.check("SELECT * FROM customers; DROP TABLE orders;")
        assert not result.passed

    def test_single_statement_passes(self):
        """A single SELECT statement must pass."""
        result = guardrails.check("SELECT * FROM customers")
        assert result.passed


class TestRule4DangerousFunctions:
    """Rule 4: Dangerous MySQL functions must be detected."""

    def test_sleep_blocked(self):
        """SLEEP function must be blocked."""
        result = guardrails.check("SELECT SLEEP(5)")
        assert not result.passed
        assert "Dangerous" in result.blocked_reason

    def test_benchmark_blocked(self):
        """BENCHMARK function must be blocked."""
        result = guardrails.check("SELECT BENCHMARK(1000000, SHA1('test'))")
        assert not result.passed
        assert "Dangerous" in result.blocked_reason

    def test_load_file_blocked(self):
        """LOAD_FILE must be blocked."""
        result = guardrails.check("SELECT LOAD_FILE('/etc/passwd')")
        assert not result.passed
        assert "Dangerous" in result.blocked_reason

    def test_outfile_blocked(self):
        """INTO OUTFILE must be blocked."""
        result = guardrails.check("SELECT * FROM customers INTO OUTFILE '/tmp/data.csv'")
        assert not result.passed
        assert "Dangerous" in result.blocked_reason


class TestRule5SubqueryDepth:
    """Rule 5: Excessive subquery nesting must be rejected."""

    def test_shallow_subquery_passes(self):
        """1 level of subquery must pass."""
        sql = "SELECT * FROM customers WHERE id IN (SELECT customer_id FROM orders)"
        result = guardrails.check(sql)
        assert result.passed

    def test_3_level_subquery_passes(self):
        """3 levels of subquery must pass."""
        sql = "SELECT * FROM customers WHERE id IN (SELECT customer_id FROM orders WHERE product_id IN (SELECT id FROM products WHERE category IN (SELECT DISTINCT category FROM products)))"
        result = guardrails.check(sql)
        assert result.passed

    def test_4_level_subquery_blocked(self):
        """4+ levels of subquery must be blocked."""
        sql = "SELECT * FROM customers WHERE id IN (SELECT customer_id FROM orders WHERE product_id IN (SELECT id FROM products WHERE price > (SELECT AVG(price) FROM products WHERE category IN (SELECT DISTINCT category FROM products))))"
        result = guardrails.check(sql)
        assert not result.passed
        assert "complexity" in result.blocked_reason.lower()


class TestRule6AutoLimit:
    """Rule 6: Auto-LIMIT injection."""

    def test_limit_added_when_missing(self):
        """LIMIT should be added when not present."""
        result = guardrails.check("SELECT * FROM customers")
        assert result.passed
        assert "LIMIT" in result.modified_sql
        assert any("limit" in w.lower() for w in result.warnings)

    def test_existing_limit_preserved(self):
        """Existing LIMIT should not be doubled."""
        result = guardrails.check("SELECT * FROM customers LIMIT 10")
        assert result.passed
        # Should not add another LIMIT
        assert result.modified_sql.count("LIMIT") == 1


class TestRule7CommentStrip:
    """Rule 7: SQL comments must be removed."""

    def test_single_line_comment_stripped(self):
        """Single-line comments must be stripped."""
        result = guardrails.check("SELECT * FROM customers -- this is a comment")
        assert result.passed
        assert "--" not in result.modified_sql

    def test_multi_line_comment_stripped(self):
        """Multi-line comments must be stripped."""
        result = guardrails.check("SELECT /* hidden */ * FROM customers")
        assert result.passed
        assert "/*" not in result.modified_sql
        assert "*/" not in result.modified_sql

    def test_select_passes_clean(self):
        """Clean SELECT statement should pass all rules."""
        result = guardrails.check("SELECT id, name, email FROM customers WHERE country = 'US' ORDER BY name")
        assert result.passed
        assert result.blocked_reason is None
