"""
Guardrail Tests

Tests for every guardrail rule: dangerous queries must be blocked and safe
ones must pass, with the row limit applied. No database is needed.
"""

import pytest

from sql.guardrails import SQLGuardrails

# log_blocked=False: blocked queries are not written to guardrail_log in tests
guardrails = SQLGuardrails(max_rows=1000, log_blocked=False)

ALLOWED = {"customers", "orders", "products"}


def check(sql: str):
    """Check with the table allowlist of the sample database."""
    return guardrails.check(sql, allowed_tables=ALLOWED, database_name="nlquery")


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


class TestCommentHandling:
    """Comments are stripped without corrupting string literals."""

    def test_hash_inside_string_preserved(self):
        result = check("SELECT * FROM customers WHERE name LIKE '%#%'")
        assert result.passed
        assert "'%#%'" in result.modified_sql

    def test_dashes_inside_string_preserved(self):
        result = check("SELECT * FROM customers WHERE name = 'a--b'")
        assert result.passed
        assert "'a--b'" in result.modified_sql

    @pytest.mark.parametrize("sql", [
        "SELECT name FROM customers /*!50000 WHERE SLEEP(30)=0 */",
        "SELECT /*+ MAX_EXECUTION_TIME(1) */ * FROM customers",
        "SELECT name FROM customers /*! UNION SELECT user FROM mysql.user */",
    ])
    def test_executable_comments_blocked(self, sql):
        result = check(sql)
        assert not result.passed
        assert "executable_comment" in result.rules_applied


class TestReadOnlyStatement:
    """Only SELECT / WITH statements may run (allowlist, not denylist)."""

    @pytest.mark.parametrize("sql", [
        "SET SESSION transaction_read_only=0, @x='LIMIT'",
        "SET PASSWORD = 'LIMIT'",
        "TABLE customers",
        "VALUES ROW(1)",
        "HANDLER customers OPEN",
        "CALL some_procedure()",
        "SHOW TABLES",
        "DO 1",
        "KILL 42",
        "LOCK TABLES customers READ",
        "GRANT SELECT ON *.* TO 'x'@'%'",
        "FLUSH PRIVILEGES",
    ])
    def test_non_select_blocked(self, sql):
        assert not check(sql).passed

    def test_cte_allowed(self):
        result = check("WITH t AS (SELECT id FROM customers) SELECT * FROM t")
        assert result.passed

    def test_union_allowed(self):
        result = check("(SELECT id FROM customers) UNION (SELECT id FROM orders)")
        assert result.passed


class TestIntoLockingVariables:
    @pytest.mark.parametrize("sql,rule", [
        ("SELECT id INTO @x FROM customers", "into_clause"),
        ("SELECT * FROM customers FOR UPDATE", "locking_clause"),
        ("SELECT * FROM customers FOR SHARE", "locking_clause"),
        ("SELECT * FROM customers LOCK IN SHARE MODE", "locking_clause"),
        ("SELECT @@version", "variable_use"),
        ("SELECT @a := 1", "variable_use"),
    ])
    def test_blocked(self, sql, rule):
        result = check(sql)
        assert not result.passed
        assert rule in result.rules_applied

    def test_at_sign_inside_string_allowed(self):
        assert check("SELECT * FROM customers WHERE email LIKE '%@gmail.com'").passed


class TestRestrictedTables:
    """System schemas, NLQuery's own tables and unknown tables are blocked."""

    @pytest.mark.parametrize("sql", [
        "SELECT session_id, encrypted_password FROM database_connections",
        "SELECT session_id, question FROM query_history",
        "SELECT * FROM guardrail_log",
        "SELECT * FROM query_feedback",
        "SELECT * FROM few_shot_candidates",
        "SELECT ID, INFO FROM information_schema.PROCESSLIST",
        "SELECT * FROM performance_schema.session_variables",
        "SELECT user, authentication_string FROM mysql.user",
        "SELECT * FROM sys.version",
        "SELECT * FROM otherdb.customers",
        "SELECT * FROM secret_table",
        "SELECT * FROM customers WHERE id IN (SELECT 1 FROM query_history)",
    ])
    def test_blocked(self, sql):
        result = check(sql)
        assert not result.passed
        assert "restricted_table" in result.rules_applied

    def test_qualified_with_own_database_allowed(self):
        assert check("SELECT * FROM nlquery.customers").passed

    def test_system_tables_blocked_without_allowlist(self):
        assert not guardrails.check("SELECT * FROM database_connections").passed


class TestRowLimit:
    def test_large_limit_capped(self):
        result = check("SELECT * FROM orders LIMIT 100000000")
        assert result.passed
        assert result.modified_sql.endswith("LIMIT 1000")
        assert "row_cap" in result.rules_applied

    def test_offset_comma_limit_capped(self):
        result = check("SELECT * FROM orders LIMIT 5, 100000000")
        assert result.modified_sql.endswith("LIMIT 5, 1000")

    def test_limit_offset_kept(self):
        result = check("SELECT * FROM orders LIMIT 10 OFFSET 5")
        assert result.modified_sql.endswith("LIMIT 10 OFFSET 5")

    def test_limit_word_in_string_does_not_skip_cap(self):
        result = check("SELECT * FROM orders a, orders b WHERE 'LIMIT' <> ''")
        assert result.passed
        assert result.modified_sql.endswith("LIMIT 1000")

    def test_limit_in_subquery_does_not_skip_outer_cap(self):
        result = check("SELECT * FROM customers WHERE id IN (SELECT customer_id FROM orders LIMIT 5)")
        assert result.modified_sql.endswith("LIMIT 1000")

    def test_non_numeric_limit_blocked(self):
        assert not check("SELECT * FROM orders LIMIT (SELECT 5)").passed


class TestMoreDangerousFunctions:
    @pytest.mark.parametrize("sql", [
        "SELECT UPDATEXML(1, CONCAT(0x7e, (SELECT 1)), 1)",
        "SELECT EXTRACTVALUE(1, CONCAT(0x7e, 1))",
        "SELECT RELEASE_LOCK('x')",
        "SELECT IS_FREE_LOCK('x')",
    ])
    def test_blocked(self, sql):
        result = check(sql)
        assert not result.passed
        assert "dangerous_function" in result.rules_applied


class TestRealisticQueriesPass:
    @pytest.mark.parametrize("sql", [
        "SELECT c.id, c.name, SUM(o.total_amount) AS total_spent\nFROM customers c\n"
        "JOIN orders o ON c.id = o.customer_id\nGROUP BY c.id, c.name\nORDER BY total_spent DESC\nLIMIT 10;",
        "SELECT p.category, AVG(o.total_amount) FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.category",
        "SELECT YEAR(order_date) AS y, SUM(total_amount) FROM orders "
        "WHERE order_date >= DATE_SUB('2025-01-01', INTERVAL 3 MONTH) GROUP BY y",
        "SELECT GROUP_CONCAT(name SEPARATOR ', ') FROM customers",
        "SELECT c.id, MAX(o.order_date) AS last_order FROM customers c LEFT JOIN orders o ON c.id = o.customer_id "
        "WHERE c.tier IN ('gold', 'platinum') GROUP BY c.id "
        "HAVING last_order IS NULL OR last_order < DATE_SUB((SELECT MAX(order_date) FROM orders), INTERVAL 6 MONTH)",
        "SELECT COUNT(*) FROM orders WHERE order_date BETWEEN '2025-03-01 10:30:00' AND '2025-03-31'",
    ])
    def test_passes(self, sql):
        result = check(sql)
        assert result.passed, result.blocked_reason
