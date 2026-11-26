"""FastAPI application for the Editorial Design Library.

The factory wires configuration, session middleware, the request-size guard and
the three routers: pages, the bearer-token ingestion API and the session JSON API.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app import APP_VERSION, db
from app.config import APP_ROOT, Settings, load_settings
from app.routes import browser_api, ingestion_api, pages

logger = logging.getLogger("edl")

SESSION_MAX_AGE = 60 * 60 * 24 * 30  # 30 days
REQUEST_OVERHEAD_BYTES = 1024 * 1024


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        resolved.ensure_directories()
        db.initialise(resolved.database_path)
        logger.info(
            "Starting %s in %s; data=%s database=%s",
            APP_VERSION,
            resolved.app_env,
            resolved.data_dir,
            resolved.database_path,
        )
        if resolved.data_dir_inside_repo:
            logger.warning(
                "DATA_DIR (%s) is inside the code directory. A deploy that "
                "replaces the code directory can remove user data; move it "
                "outside before storing real content.",
                resolved.data_dir,
            )
        if not resolved.auth_enabled:
            logger.warning(
                "AUTH_ENABLED is off: pages, images and the browser API are open, "
                "and ingestion is limited to this machine. Do not expose this "
                "instance publicly."
            )
        if resolved.session_secret_is_ephemeral:
            logger.warning(
                "SESSION_SECRET is not set; a generated key is used and sessions "
                "end when the process restarts."
            )
        yield

    app = FastAPI(
        title="Editorial Design Library",
        version=APP_VERSION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = resolved

    async def limit_request_body(request: Request, call_next):
        """Refuse an oversized body before multipart parsing spools it to disk."""
        if request.method in {"POST", "PUT", "PATCH"}:
            raw_length = request.headers.get("content-length")
            if raw_length and raw_length.isdigit():
                if int(raw_length) > resolved.max_story_bytes + REQUEST_OVERHEAD_BYTES:
                    return JSONResponse(
                        {"error": "Request body is too large"}, status_code=413
                    )
        return await call_next(request)

    app.middleware("http")(limit_request_body)
    app.add_middleware(
        SessionMiddleware,
        secret_key=resolved.session_secret,
        session_cookie="edl_session",
        max_age=SESSION_MAX_AGE,
        same_site="lax",
        https_only=resolved.secure_cookies,
    )
    app.mount("/static", StaticFiles(directory=str(APP_ROOT / "static")), name="static")

    @app.get("/health")
    def health():
        """Minimal public health check: no private data, no auth."""
        if not db.ping(resolved.database_path):
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return {"status": "ok", "version": APP_VERSION}

    app.include_router(pages.router)
    app.include_router(ingestion_api.router)
    app.include_router(browser_api.router)

    return app


app = create_app()
