"""
ApexGrid Backend — FastAPI
Production-ready F1 visual intelligence, telemetry, AI, and community platform.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import get_settings
from database import Base, SessionLocal, check_db_health, engine, ensure_schema_columns
from routers.ai_router import router as ai_router
from routers.auth_router import router as auth_router
from routers.community_router import router as community_router
from routers.f1_router import router as f1_router
from routers.rooms_router import router as rooms_router
from seed import seed_initial_data
from services.errors import UpstreamServiceError

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("apexgrid.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns()
    with SessionLocal() as db:
        seed_initial_data(db)
    logger.info("ApexGrid backend started (env=%s, docs=%s)", settings.app_env, settings.enable_docs)
    yield
    logger.info("ApexGrid backend shutting down")


app = FastAPI(
    title="ApexGrid API",
    description="F1 Visual Intelligence Platform Backend",
    version="2.0.0",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def security_and_observability_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


@app.exception_handler(UpstreamServiceError)
async def upstream_error_handler(_request: Request, exc: UpstreamServiceError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": "upstream_error", "service": exc.service, "detail": exc.detail},
    )


@app.get("/")
def root():
    return {"status": "ApexGrid API running", "version": "2.0.0", "env": settings.app_env}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    db_ok = check_db_health()
    redis_status = "disabled"
    if settings.redis_url:
        try:
            import redis

            r = redis.Redis.from_url(settings.redis_url, socket_timeout=1.5)
            r.ping()
            redis_status = "ok"
        except Exception:
            redis_status = "unavailable"
    if not db_ok:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unavailable", "redis": redis_status},
        )
    return {"status": "ready", "database": "ok", "redis": redis_status}


app.include_router(auth_router)
app.include_router(f1_router)
app.include_router(ai_router)
app.include_router(community_router)
app.include_router(rooms_router)
