"""
API-level tests with FastAPI's TestClient.

The application lifespan (DB wait, table creation) is not started, and the
database / LLM touch points are patched, so no external service is needed.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import main
from api import deps
from api.routes import query as query_route

client = TestClient(main.app)
SID = str(uuid.uuid4())
HEADERS = {"X-Session-ID": SID}


class TestSessionHeader:
    @pytest.mark.parametrize("method,path", [
        ("get", "/v1/history"),
        ("get", "/v1/connections"),
        ("post", "/v1/connections/abc/set-default"),
        ("delete", "/v1/connections/abc"),
    ])
    def test_missing_session_rejected(self, method, path):
        assert getattr(client, method)(path).status_code == 400

    def test_invalid_session_rejected(self):
        r = client.get("/v1/history", headers={"X-Session-ID": "anonymous"})
        assert r.status_code == 400

    def test_query_requires_session(self):
        r = client.post("/v1/query", json={"question": "hi"})
        assert r.status_code == 400

    def test_feedback_requires_session(self):
        r = client.post("/v1/feedback", json={"query_id": "x", "is_correct": True})
        assert r.status_code == 400


class TestQueryValidation:
    def test_empty_question(self):
        r = client.post("/v1/query", json={"question": "   "}, headers=HEADERS)
        assert r.status_code == 422

    def test_question_too_long(self):
        r = client.post("/v1/query", json={"question": "x" * 2001}, headers=HEADERS)
        assert r.status_code == 422

    def test_paid_model_rejected(self):
        r = client.post(
            "/v1/query",
            json={"question": "count customers", "provider": "openrouter", "model": "vendor/paid-model"},
            headers=HEADERS,
        )
        assert r.status_code == 400
        assert "not enabled" in r.json()["detail"]

    def test_unknown_connection_is_404_not_default_db(self):
        from database.connection_manager import ConnectionNotFound
        with patch.object(deps, "get_saved_connection", side_effect=ConnectionNotFound()):
            r = client.post(
                "/v1/query", json={"question": "count customers", "connection_id": "nope"}, headers=HEADERS,
            )
        assert r.status_code == 404


class TestSqlOverrideGuardrails:
    """Manually edited SQL goes through exactly the same guardrails."""

    def _target(self):
        extractor = SimpleNamespace(table_names=lambda: ["customers", "orders", "products"])
        return deps.QueryTarget(engine=None, schema_extractor=extractor, database_name="nlquery")

    def test_system_table_blocked_and_not_executed(self):
        with patch.object(query_route, "resolve_target", return_value=self._target()), \
                patch.object(query_route, "execute_query") as execute, \
                patch.object(query_route, "_save_history"), \
                patch.object(query_route._guardrails, "_log_enabled", False):
            r = client.post(
                "/v1/query",
                json={"question": "x", "sql_override": "SELECT * FROM database_connections"},
                headers=HEADERS,
            )
        body = r.json()
        assert r.status_code == 200
        assert body["guardrail_blocked"] is True
        assert "restricted_table" in body["guardrail"]["rules_applied"]
        execute.assert_not_called()

    def test_safe_override_executes_checked_sql(self):
        from sql.executor import ExecutionResult
        with patch.object(query_route, "resolve_target", return_value=self._target()), \
                patch.object(query_route, "execute_query", return_value=ExecutionResult(
                    rows=[{"n": 1}], columns=["n"], row_count=1)) as execute, \
                patch.object(query_route, "_save_history"):
            r = client.post(
                "/v1/query",
                json={"question": "x", "sql_override": "SELECT COUNT(*) AS n FROM customers -- note"},
                headers=HEADERS,
            )
        assert r.status_code == 200
        executed_sql = execute.call_args[0][0]
        assert "--" not in executed_sql and executed_sql.endswith("LIMIT 1000")
        assert r.json()["results"] == [{"n": 1}]


class TestRateLimit:
    def test_429_with_retry_after(self):
        limiter = deps.SlidingWindowRateLimiter(limit_per_minute=2)
        with patch.object(deps, "llm_rate_limiter", limiter):
            codes = [
                client.post("/v1/query", json={"question": "  "}, headers=HEADERS).status_code
                for _ in range(3)
            ]
            last = client.post("/v1/query", json={"question": "  "}, headers=HEADERS)
        assert codes[:2] == [422, 422]
        assert codes[2] == 429
        assert int(last.headers["Retry-After"]) >= 1


class TestSecurityHeaders:
    def test_headers_present(self):
        r = client.get("/")
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"

    def test_cors_rejects_unknown_origin(self):
        r = client.options(
            "/v1/history",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" not in {k.lower() for k in r.headers}
