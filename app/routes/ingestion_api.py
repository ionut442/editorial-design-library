"""Ingestion API.

When INGEST_TOKEN is set the token is required: it is compared in constant time,
never accepted from a query string, and cannot be used to reach a page route.
When no token is configured (the passwordless local mode), uploads are accepted
from this machine only. Errors are JSON and never include the expected token or
filesystem paths.
"""

from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from app import db
from app.repositories import stories as story_repo
from app.services.ingestion import ID_PATTERN, IngestionError, ingest_story

logger = logging.getLogger("edl.ingestion_api")

router = APIRouter(prefix="/api", tags=["ingestion"])


LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


def _require_token(request: Request) -> None:
    settings = request.app.state.settings
    expected = settings.ingest_token
    if expected:
        header = request.headers.get("authorization", "")
        scheme, _, value = header.partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(
            value.strip(), expected
        ):
            raise HTTPException(
                status_code=401,
                detail="A valid bearer token is required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return
    host = request.client.host if request.client else ""
    if host not in LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=403,
            detail="Ingestion without a token is limited to this machine",
        )


@router.get("/stories")
def list_stories(request: Request):
    """Ids, hashes and revisions, so a client can upload incrementally."""
    _require_token(request)
    settings = request.app.state.settings
    with db.open_db(settings.database_path) as connection:
        rows = story_repo.list_versions(connection)
    return {
        "stories": [
            {
                "id": row["id"],
                "revision": row["revision"],
                "content_hash": row["content_hash"],
                "updated_at": row["updated_at"],
                "deleted": row["deleted_at"] is not None,
            }
            for row in rows
        ]
    }


@router.post("/stories")
async def create_story(
    request: Request,
    metadata: str = Form(...),
    files: list[UploadFile] = File(default=[]),
):
    """Create or update one story from metadata plus its ordered spread files."""
    _require_token(request)
    settings = request.app.state.settings

    try:
        result = await ingest_story(settings, metadata, files)
    except IngestionError as exc:
        body: dict[str, object] = {"error": exc.message}
        if exc.field:
            body["field"] = exc.field
        return JSONResponse(body, status_code=exc.status_code)

    return JSONResponse(
        {
            "status": result.status,
            "id": result.story_id,
            "revision": result.revision,
            "content_hash": result.content_hash,
            "spreads": result.spread_count,
        },
        status_code=201 if result.status == "added" else 200,
    )


@router.delete("/stories/{story_id}")
def delete_story(request: Request, story_id: str):
    """Tombstone a source story; saved collection references are preserved."""
    _require_token(request)
    if not ID_PATTERN.match(story_id):
        return JSONResponse({"error": "Unknown story"}, status_code=404)

    settings = request.app.state.settings
    with db.open_db(settings.database_path) as connection:
        status, spreads = story_repo.tombstone_story(connection, story_id)

    if status == "missing":
        return JSONResponse({"error": "Unknown story"}, status_code=404)
    if status == "already_deleted":
        return {"status": "already_deleted", "id": story_id, "spreads": 0}
    logger.info("Deleted story %s (%s spreads tombstoned)", story_id, spreads)
    return {"status": "deleted", "id": story_id, "spreads": spreads}
