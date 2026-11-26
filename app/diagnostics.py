"""Temporary M0 diagnostics: persistence probe and authenticated AVIF delivery.

These endpoints exist only to satisfy the M0 gate in DEVELOPMENT_PLAN.md and are
removed (ENABLE_DIAGNOSTICS=0) once the gate is approved. They are not part of
the product API and must not grow into the M1 ingestion endpoints.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse

from app import APP_VERSION, auth, db

logger = logging.getLogger("edl.diagnostics")

router = APIRouter(prefix="/_diag", tags=["diagnostics"])

CHUNK_SIZE = 64 * 1024
AVIF_BRANDS = (b"avif", b"avis")


def _settings(request: Request):
    return request.app.state.settings


def _guard(request: Request, csrf: str | None = None):
    """Return the settings, or raise/redirect when the request is not allowed."""
    settings = _settings(request)
    if not settings.diagnostics_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    if not auth.is_authenticated(request):
        raise HTTPException(status_code=401, detail="Sign in first")
    if csrf is not None and not auth.verify_csrf(request, csrf):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")
    return settings


def looks_like_avif(header: bytes) -> bool:
    """A minimal structural check: an ISO-BMFF ftyp box naming an AVIF brand."""
    if len(header) < 12 or header[4:8] != b"ftyp":
        return False
    return any(brand in header for brand in AVIF_BRANDS)


@router.post("/probe")
def write_probe(request: Request, csrf_token: str = Form("")):
    settings = _guard(request, csrf_token)
    token = secrets.token_hex(8)
    with db.open_db(settings.database_path) as connection:
        row = db.write_probe(connection, token, APP_VERSION)
    logger.info("Wrote persistence probe %s at %s", row["token"], row["written_at"])
    return RedirectResponse("/", status_code=303)


@router.post("/upload")
async def upload_avif(
    request: Request,
    image: UploadFile = File(...),
    csrf_token: str = Form(""),
):
    settings = _guard(request, csrf_token)

    incoming = settings.media_dir / f".incoming-{uuid.uuid4().hex}"
    digest = hashlib.sha256()
    total = 0
    header = b""

    try:
        with incoming.open("wb") as handle:
            while chunk := await image.read(CHUNK_SIZE):
                if not header:
                    header = chunk[:32]
                total += len(chunk)
                if total > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Image exceeds the {settings.max_upload_bytes} byte limit",
                    )
                digest.update(chunk)
                handle.write(chunk)

        if total == 0:
            raise HTTPException(status_code=422, detail="The uploaded file is empty")
        if not looks_like_avif(header):
            raise HTTPException(
                status_code=422, detail="The uploaded file is not an AVIF image"
            )

        storage_name = f"{uuid.uuid4().hex}.avif"
        final_path = settings.media_dir / "assets" / storage_name
        incoming.replace(final_path)
    finally:
        incoming.unlink(missing_ok=True)

    try:
        with db.open_db(settings.database_path) as connection:
            asset_id = db.insert_asset(
                connection,
                storage_name=storage_name,
                sha256=digest.hexdigest(),
                size_bytes=total,
                content_type="image/avif",
            )
    except Exception:
        # Never publish an asset row that does not exist, and never keep a file
        # the database does not reference.
        final_path.unlink(missing_ok=True)
        raise

    logger.info("Stored AVIF asset %s (%s bytes, sha256 %s)", asset_id, total, digest.hexdigest())
    return RedirectResponse("/", status_code=303)


@router.get("/files/{asset_id}")
def serve_asset(request: Request, asset_id: int):
    settings = _guard(request)

    with db.open_db(settings.database_path) as connection:
        asset = db.get_asset(connection, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Not found")

    path = settings.media_dir / "assets" / asset["storage_name"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Not found")

    return FileResponse(
        path,
        media_type=asset["content_type"],
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
