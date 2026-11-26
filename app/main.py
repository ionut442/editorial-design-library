"""FastAPI application for the Editorial Design Library.

Local-first build: a private library of ingested stories, with a bearer-token
ingestion API and a provisional gallery. Explore search, collections and the
approved design system are later milestones (see DEVELOPMENT_PLAN.md).
"""

from __future__ import annotations

import json
import logging
import shutil
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app import APP_VERSION, auth, db
from app.config import APP_ROOT, Settings, load_settings
from app.repositories import stories as story_repo
from app.routes import ingestion_api
from app.services.storage import Storage, StorageError

logger = logging.getLogger("edl")

SESSION_MAX_AGE = 60 * 60 * 24 * 30  # 30 days
REQUEST_OVERHEAD_BYTES = 1024 * 1024

templates = Jinja2Templates(directory=str(APP_ROOT / "templates"))


def human_bytes(value: int | None) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def page_label(pages: list[int]) -> str:
    """A short source-page label such as `pp. 12-13`, empty when unknown."""
    if len(pages) == 2:
        return f"pp. {pages[0]}-{pages[1]}"
    if len(pages) == 1:
        return f"p. {pages[0]}"
    if len(pages) > 2:
        return "pp. " + ", ".join(str(page) for page in pages)
    return ""


templates.env.filters["filesize"] = human_bytes
templates.env.filters["page_label"] = page_label
templates.env.globals["app_version"] = APP_VERSION


def _index_context(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    with db.open_db(settings.database_path) as connection:
        cards = story_repo.list_cards(connection)
        stats = story_repo.library_stats(connection)

    usage = shutil.disk_usage(settings.data_dir)
    return {
        "stories": cards,
        "stats": stats,
        "data_dir": str(settings.data_dir),
        "data_dir_inside_repo": settings.data_dir_inside_repo,
        "disk_free": usage.free,
        "disk_total": usage.total,
        "max_upload_bytes": settings.max_upload_bytes,
        "app_env": settings.app_env,
        "session_secret_is_ephemeral": settings.session_secret_is_ephemeral,
        "csrf_token": auth.csrf_token(request),
    }


def _story_context(connection, story_id: str) -> dict[str, Any] | None:
    story = story_repo.get_story(connection, story_id)
    if story is None:
        return None
    spreads = []
    for row in story_repo.get_spreads(connection, story_id):
        pages = json.loads(row["pages"]) if row["pages"] else []
        spreads.append(
            {
                "spread_id": row["spread_id"],
                "position": row["position"],
                "width": row["width"],
                "height": row["height"],
                "size_bytes": row["size_bytes"],
                "sha256": row["sha256"],
                "pages": pages,
            }
        )
    return {
        "story": story,
        "spreads": spreads,
        "keywords": story_repo.get_keywords(connection, story_id),
    }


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

    @app.get("/login", response_class=HTMLResponse)
    def login_form(request: Request):
        if auth.is_authenticated(request):
            return RedirectResponse("/", status_code=303)
        return templates.TemplateResponse(
            request,
            "login.html",
            {"csrf_token": auth.csrf_token(request), "error": None},
        )

    @app.post("/login", response_class=HTMLResponse)
    def login_submit(
        request: Request,
        password: str = Form(""),
        csrf_token: str = Form(""),
    ):
        if not auth.verify_csrf(request, csrf_token):
            return templates.TemplateResponse(
                request,
                "login.html",
                {
                    "csrf_token": auth.csrf_token(request),
                    "error": "Your session expired. Try again.",
                },
                status_code=403,
            )
        if not auth.verify_password(password, resolved.password_hash):
            logger.warning(
                "Failed sign-in attempt from %s",
                request.client.host if request.client else "unknown",
            )
            return templates.TemplateResponse(
                request,
                "login.html",
                {"csrf_token": auth.csrf_token(request), "error": "Incorrect password."},
                status_code=401,
            )
        auth.sign_in(request)
        logger.info("Owner signed in")
        return RedirectResponse("/", status_code=303)

    @app.post("/logout")
    def logout(request: Request, csrf_token: str = Form("")):
        if not auth.is_authenticated(request):
            return RedirectResponse("/login", status_code=303)
        if not auth.verify_csrf(request, csrf_token):
            return RedirectResponse("/", status_code=303)
        auth.sign_out(request)
        return RedirectResponse("/login", status_code=303)

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        if not auth.is_authenticated(request):
            return RedirectResponse("/login", status_code=303)
        response = templates.TemplateResponse(request, "index.html", _index_context(request))
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.get("/item/{story_id}", response_class=HTMLResponse)
    def story_details(request: Request, story_id: str):
        if not auth.is_authenticated(request):
            return RedirectResponse("/login", status_code=303)

        with db.open_db(resolved.database_path) as connection:
            context = _story_context(connection, story_id)
        if context is None:
            response = templates.TemplateResponse(
                request, "not_found.html", {"csrf_token": auth.csrf_token(request)},
                status_code=404,
            )
            response.headers["Cache-Control"] = "private, no-store"
            return response

        context["csrf_token"] = auth.csrf_token(request)
        response = templates.TemplateResponse(request, "story.html", context)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.get("/files/{story_id}/{spread_id}")
    def serve_spread(request: Request, story_id: str, spread_id: str):
        """Private, revision-aware image delivery: authentication precedes bytes."""
        if not auth.is_authenticated(request):
            raise HTTPException(status_code=401, detail="Sign in first")

        with db.open_db(resolved.database_path) as connection:
            row = story_repo.get_spread(connection, story_id, spread_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")

        try:
            path = Storage(resolved).path_for(row["storage_key"])
        except StorageError:
            raise HTTPException(status_code=404, detail="Not found")
        if not path.is_file():
            logger.error("Missing image file for %s/%s: %s", story_id, spread_id, path)
            raise HTTPException(status_code=404, detail="Not found")

        return FileResponse(
            path,
            media_type="image/avif",
            headers={
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "ETag": f'"{row["sha256"]}"',
            },
        )

    app.include_router(ingestion_api.router)

    return app


app = create_app()
