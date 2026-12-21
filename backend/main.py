"""
NLQuery FastAPI Application Entry Point

Main application setup with middleware, routes, CORS, and lifecycle events.
"""

import asyncio
import logging
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.models import HealthResponse
from api.routes import connections, feedback, history, query, schema
from config import settings
from database.connection import app_engine, check_database_health, init_system_tables
from database.connection_manager import engine_cache
from database.encryption import validate_encryption_key
from llm.providers import get_available_providers

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: startup and shutdown events."""
    # ── Startup ──
    logger.info(f"Starting {settings.app_name}...")

    # Fail fast on a malformed ENCRYPTION_KEY instead of on first use.
    validate_encryption_key()

    # Wait for database to be ready (with retries for Docker startup)
    max_retries = 30
    for attempt in range(max_retries):
        if check_database_health():
            logger.info("Database connection established")
            break
        logger.warning(f"Database not ready (attempt {attempt + 1}/{max_retries}). Retrying in 2s...")
        await asyncio.sleep(2)
    else:
        logger.error("Could not connect to database after max retries")

    # Initialize system tables
    try:
        init_system_tables(app_engine)
    except Exception as e:
        logger.error(f"Failed to initialize system tables: {e}")

    logger.info(f"{settings.app_name} started successfully")
    yield

    # ── Shutdown ──
    logger.info(f"{settings.app_name} shutting down...")
    engine_cache.clear()


# Create FastAPI app
app = FastAPI(
    title="NLQuery API",
    description="Text-to-SQL with guardrails, hallucination detection and confidence scoring",
    version="1.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)

# ── CORS Middleware ──
# Explicit origins, methods and headers. No cookies are used (the session ID
# travels in a header), so credentials are not allowed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Session-ID"],
    expose_headers=["Retry-After"],
    max_age=600,
)

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


# ── Request Logging Middleware ──
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every incoming request with timing information."""
    start_time = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start_time) * 1000

    for header, value in _SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    response.headers.setdefault("Cache-Control", "no-store")

    # Path only: query strings may carry identifiers we don't want in logs.
    logger.info(
        f"{request.method} {request.url.path} -> {response.status_code} "
        f"({duration_ms:.0f}ms)"
    )
    return response


# ── Routes ──
app.include_router(query.router, prefix="/v1", tags=["Query"])
app.include_router(schema.router, prefix="/v1", tags=["Schema"])
app.include_router(history.router, prefix="/v1", tags=["History"])
app.include_router(feedback.router, prefix="/v1", tags=["Feedback"])
app.include_router(connections.router, prefix="/v1", tags=["Connections"])


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    """Check application health including database and LLM provider status."""
    db_healthy = check_database_health()
    providers = get_available_providers()

    return HealthResponse(
        status="ok" if db_healthy else "degraded",
        database=db_healthy,
        providers=providers,
    )


@app.get("/", tags=["Root"])
async def root():
    """API root — redirects to docs."""
    return {
        "name": "NLQuery API",
        "version": app.version,
        "docs": "/docs" if settings.enable_docs else None,
        "health": "/health",
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler for unhandled errors."""
    logger.error(f"Unhandled error on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again."},
    )
