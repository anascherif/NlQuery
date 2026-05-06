"""
NLQuery FastAPI Application Entry Point

Main application setup with middleware, routes, CORS, and lifecycle events.
"""

import logging
import time
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from database.connection import check_database_health, init_system_tables, app_engine
from api.models import HealthResponse
from api.routes import query, schema, history, feedback, connections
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

    # Wait for database to be ready (with retries for Docker startup)
    max_retries = 30
    for attempt in range(max_retries):
        if check_database_health():
            logger.info("Database connection established")
            break
        logger.warning(f"Database not ready (attempt {attempt + 1}/{max_retries}). Retrying in 2s...")
        time.sleep(2)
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


# Create FastAPI app
app = FastAPI(
    title="NLQuery API",
    description="Text-to-SQL with AI Guardrails and Confidence Scoring",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS Middleware ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://frontend:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request Logging Middleware ──
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every incoming request with timing information."""
    start_time = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000

    logger.info(
        f"{request.method} {request.url.path} → {response.status_code} "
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
async def health_check() -> HealthResponse:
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
        "version": "1.0.0",
        "docs": "/docs",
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
