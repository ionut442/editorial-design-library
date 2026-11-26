"""FastAPI application for the Editorial Design Library.

M0 scope only: a protected, minimal application that proves the database and
image files survive a restart and a redeploy on the target host.
"""

from __future__ import annotations

import logging
import os
import platform
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app import APP_VERSION, auth, db, diagnostics
from app.config import APP_ROOT, Settings, load_settings

logger = logging.getLogger("edl")

SESSION_MAX_AGE = 60 * 60 * 24 * 30  # 30 days
ENVIRONMENT_KEYS = (
    "ALTARE",
    "ALTARE_ENV",
    "ALTARE_DEPLOY",
    "ALTARE_GIT_REPO",
    "ALTARE_GIT_BRANCH",
    "ALTARE_GIT_COMMIT_SHA",
    "ALTARE_URL",
)

templates = Jinja2Templates(directory=str(APP_ROOT / "templates"))


def human_bytes(value: int | None) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


templates.env.filters["filesize"] = human_bytes
templates.env.globals["app_version"] = APP_VERSION


def _environment_rows() -> list[tuple[str, str]]:
    rows = [
        ("APP_ENV", os.environ.get("APP_ENV") or "(not set)"),
        ("Python", platform.python_version()),
        ("Platform", platform.platform()),
    ]
    for key in ENVIRONMENT_KEYS:
        rows.append((key, os.environ.get(key) or "--"))
    return rows


def _index_context(request: Request) -> dict[str, object]:
    settings: Settings = request.app.state.settings
    with db.open_db(settings.database_path) as connection:
        probe = db.read_probe(connection)
        assets = db.list_assets(connection)

    usage = shutil.disk_usage(settings.data_dir)
    return {
        "probe": probe,
        "assets": assets,
        "asset_bytes": sum(row["size_bytes"] for row in assets),
        "database_files": db.file_sizes(settings.database_path),
        "data_dir": str(settings.data_dir),
        "data_dir_inside_repo": settings.data_dir_inside_repo,
        "disk_free": usage.free,
        "disk_total": usage.total,
        "diagnostics_enabled": settings.diagnostics_enabled,
        "max_upload_bytes": settings.max_upload_bytes,
        "environment": _environment_rows(),
        "app_env": settings.app_env,
        "session_secret_is_ephemeral": settings.session_secret_is_ephemeral,
        "csrf_token": auth.csrf_token(request),
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        resolved.ensure_directories()
        db.initialise(resolved.database_path)
        logger.info(
            "Starting %s in %s; data=%s database=%s diagnostics=%s",
            APP_VERSION,
            resolved.app_env,
            resolved.data_dir,
            resolved.database_path,
            resolved.diagnostics_enabled,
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
            logger.warning("Failed sign-in attempt from %s", request.client.host if request.client else "unknown")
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

    app.include_router(diagnostics.router)

    return app


app = create_app()
