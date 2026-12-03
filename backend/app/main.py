"""MunGPT FastAPI application entrypoint."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import settings
from app.database import store
from app.integrations.base import http

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger("mungpt")

app = FastAPI(
    title="MunGPT API",
    description="AI-powered healthcare chatbot research platform (academic prototype).",
    version=settings.version,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins) or ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)

# Simple in-process rate limiter: 40 requests / minute / IP on mutating routes.
_buckets: dict[str, deque[float]] = defaultdict(deque)
RATE_LIMIT = 40
RATE_WINDOW = 60.0


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.method == "POST" and request.url.path.startswith("/api/"):
        client = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = _buckets[client]
        while bucket and now - bucket[0] > RATE_WINDOW:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a minute and try again."},
            )
        bucket.append(now)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


app.include_router(router)


@app.on_event("startup")
async def startup() -> None:
    store.init_db()
    logger.info(
        "MunGPT %s started (env=%s, llm=%s)", settings.version, settings.environment,
        "configured" if settings.llm_configured else "not configured",
    )


@app.on_event("shutdown")
async def shutdown() -> None:
    await http.close()


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception):
    logger.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Details were logged server-side."},
    )


# Serve the built frontend when it exists (single-origin deployment).
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(DIST / "index.html")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa_fallback(path: str) -> FileResponse:
        candidate = DIST / path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")
else:
    # API-only deployment (the container image ships without the web client).
    # Returning a bare 404 at "/" makes a healthy service look broken.
    @app.get("/", include_in_schema=False)
    async def service_root() -> dict:
        return {
            "service": "MunGPT API",
            "version": settings.version,
            "status": "ok",
            "environment": settings.environment,
            "documentation": "/docs",
            "health": "/api/health",
            "config": "/api/config",
            "note": (
                "This deployment serves the API only; the web client is hosted separately. "
                "Open /docs for the interactive API reference."
            ),
        }
