"""
API Request/Response Models

All Pydantic models for API input validation and response serialization.
"""

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

# ── Request Models ─────────────────────

class QueryRequest(BaseModel):
    """Request body for POST /v1/query."""
    question: str = Field(
        min_length=1, max_length=2000,
        description="Natural language question about the database",
    )
    provider: Optional[str] = Field(default=None, max_length=50, description="LLM provider override")
    model: Optional[str] = Field(default=None, max_length=200, description="LLM model override")
    enable_multi_query: bool = Field(default=False, description="Enable multi-query validation")
    sql_override: Optional[str] = Field(
        default=None, max_length=10_000,
        description="Manual SQL to execute instead of generating (still guardrail-checked)",
    )
    connection_id: Optional[str] = Field(
        default=None, max_length=36, description="Database connection ID to use"
    )

    @field_validator("question")
    @classmethod
    def _strip_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question cannot be empty")
        return value


class FeedbackRequest(BaseModel):
    """Request body for POST /v1/feedback."""
    query_id: str = Field(max_length=36, description="ID of the query to provide feedback on")
    is_correct: bool = Field(description="Whether the query result was correct")
    comment: Optional[str] = Field(default=None, max_length=2000, description="Optional feedback comment")


# ── Response Models ────────────────────

class ConfidenceBreakdownResponse(BaseModel):
    """Confidence score breakdown details."""
    syntax_validity: float = 0.0
    generation_confidence: float = 0.0
    back_translation_alignment: float = 0.0
    sanity_check_score: float = 0.0
    multi_query_agreement: float = 0.0


class ConfidenceResponse(BaseModel):
    """Confidence scoring response."""
    overall: float = 0.0
    breakdown: ConfidenceBreakdownResponse = Field(default_factory=ConfidenceBreakdownResponse)
    flags: list[str] = Field(default_factory=list)


class ClarificationOptionResponse(BaseModel):
    """A single clarification option."""
    description: str
    example_sql: str


class GuardrailResponse(BaseModel):
    """Guardrail check response."""
    passed: bool = True
    warnings: list[str] = Field(default_factory=list)
    blocked_reason: Optional[str] = None
    rules_applied: list[str] = Field(default_factory=list)


class QueryResponse(BaseModel):
    """Response body for POST /v1/query."""
    query_id: str = Field(description="Unique ID for this query")
    sql: Optional[str] = Field(default=None, description="Generated or provided SQL")
    explanation: Optional[str] = Field(default=None, description="Plain English explanation")
    results: Optional[list[dict[str, Any]]] = Field(default=None, description="Query result rows")
    columns: list[str] = Field(default_factory=list, description="Column names in results")
    row_count: int = Field(default=0, description="Number of rows returned")
    execution_time_ms: float = Field(default=0, description="Query execution time")
    confidence: Optional[ConfidenceResponse] = Field(default=None, description="Confidence scoring")
    guardrail: GuardrailResponse = Field(default_factory=GuardrailResponse, description="Guardrail status")
    guardrail_blocked: bool = Field(default=False, description="Whether the query was blocked")
    clarification_needed: bool = Field(default=False, description="Whether clarification is needed")
    clarification_options: list[ClarificationOptionResponse] = Field(default_factory=list)
    provider: Optional[str] = None
    model: Optional[str] = None
    error: Optional[str] = None


class SchemaColumnResponse(BaseModel):
    """Schema column info."""
    name: str
    type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_ref: Optional[str] = None
    sample_values: list[str] = Field(default_factory=list)


class SchemaTableResponse(BaseModel):
    """Schema table info."""
    name: str
    columns: list[SchemaColumnResponse] = Field(default_factory=list)
    primary_keys: list[str] = Field(default_factory=list)
    row_count: int = 0
    foreign_keys: list[dict] = Field(default_factory=list)


class SchemaResponse(BaseModel):
    """Response body for GET /v1/schema."""
    tables: list[SchemaTableResponse] = Field(default_factory=list)


class HistoryItem(BaseModel):
    """Single query history entry."""
    query_id: str
    question: str
    sql: Optional[str] = None
    confidence: Optional[float] = None
    status: str = "success"
    timestamp: str
    execution_time_ms: Optional[float] = None
    row_count: Optional[int] = None


class HistoryResponse(BaseModel):
    """Response body for GET /v1/history."""
    items: list[HistoryItem] = Field(default_factory=list)
    total: int = 0


class FeedbackResponse(BaseModel):
    """Response body for POST /v1/feedback."""
    success: bool = True
    message: str = "Feedback recorded"


class HealthResponse(BaseModel):
    """Response body for GET /health."""
    status: str = "ok"
    database: bool = True
    providers: list[dict] = Field(default_factory=list)


class ProviderInfo(BaseModel):
    """LLM provider information."""
    name: str
    configured: bool
    default_model: str
    free_models: list[str] = Field(default_factory=list)
    description: str = ""


# ── Connection Models ──────────────────

class ConnectionCreateRequest(BaseModel):
    """Request body for POST /v1/connections."""
    name: str = Field(min_length=1, max_length=255, description="Friendly connection name (e.g., 'Production DB')")
    host: str = Field(min_length=1, max_length=253, description="Database host")
    port: int = Field(default=3306, ge=1, le=65535, description="Database port")
    database: str = Field(min_length=1, max_length=64, description="Database name")
    username: str = Field(min_length=1, max_length=32, description="Database username (use a SELECT-only account)")
    password: str = Field(default="", max_length=1024, description="Database password")
    is_default: bool = Field(default=False, description="Set as default connection")

    @field_validator("name", "host", "database", "username")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class ConnectionResponse(BaseModel):
    """Single database connection in API responses."""
    id: str
    name: str
    host: str
    port: int
    database: str
    username: str
    is_default: bool = False
    status: str = "untested"  # connected | failed | untested
    last_tested: Optional[str] = None
    created_at: Optional[str] = None


class ConnectionListResponse(BaseModel):
    """Response body for GET /v1/connections."""
    connections: list[ConnectionResponse] = Field(default_factory=list)
    total: int = 0


class ConnectionTestResponse(BaseModel):
    """Response body for POST /v1/connections/{id}/test."""
    success: bool
    message: str
    response_time_ms: float = 0
    status: str = "untested"
