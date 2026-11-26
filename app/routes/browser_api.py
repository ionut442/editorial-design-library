"""Session-authenticated JSON API used by the pages.

Every route requires the website session; mutations additionally require the
session CSRF token in `X-CSRF-Token`. The ingestion bearer token is not accepted
here, and these routes never expose an unauthenticated listing.
"""

from __future__ import annotations

import secrets
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app import auth, db
from app.repositories import collections as collection_repo
from app.repositories import stories as story_repo
from app.services import search
from app.services.exports import collection_archive, story_archive

router = APIRouter(prefix="/api", tags=["browser"])

PAGE_DEFAULT = 40
PAGE_MAX = 120


class CreateCollection(BaseModel):
    name: str
    parent_id: int | None = None


class RenameCollection(BaseModel):
    name: str


class SaveItem(BaseModel):
    story_id: str
    spread_id: str | None = None


class ReorderItems(BaseModel):
    item_ids: list[int] = Field(default_factory=list)


class TransferItems(BaseModel):
    target_id: int
    item_ids: list[int] = Field(default_factory=list)
    mode: Literal["move", "copy"] = "move"


def _settings(request: Request):
    return request.app.state.settings


def _session(request: Request) -> None:
    if not _settings(request).auth_enabled:
        return
    if not auth.is_authenticated(request):
        raise HTTPException(status_code=401, detail="Sign in first")


def _mutation(request: Request) -> None:
    _session(request)
    if not auth.verify_csrf_header(request):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


def _collection_error(error: collection_repo.CollectionError) -> JSONResponse:
    return JSONResponse({"error": error.message}, status_code=error.status_code)


def _card(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "spread_count": row["spread_count"],
        "width": row["width"],
        "height": row["height"],
        "image_url": (
            f"/files/{row['id']}/{row['first_spread_id']}"
            if row["first_spread_id"]
            else None
        ),
        "story_url": f"/item/{row['id']}",
    }


def _page_bounds(limit: int, offset: int) -> tuple[int, int]:
    return max(1, min(limit, PAGE_MAX)), max(0, offset)


@router.get("/items")
def list_items(
    request: Request,
    q: str = "",
    seed: str = "",
    magazine: str = "",
    issue: str = "",
    limit: int = PAGE_DEFAULT,
    offset: int = 0,
):
    """Ranked, paginated library: no query is a stable shuffled browse."""
    _session(request)
    limit, offset = _page_bounds(limit, offset)
    seed = seed or secrets.token_hex(8)

    with db.open_db(_settings(request).database_path) as connection:
        ranked, total = search.search_library(
            connection,
            query=q,
            seed=seed,
            magazine=magazine or None,
            issue=issue or None,
            limit=limit,
            offset=offset,
        )
        cards = story_repo.cards_by_ids(connection, [row.story_id for row in ranked])

    items = []
    for row in ranked:
        card = cards.get(row.story_id)
        if card is None:
            continue
        items.append({**_card(card), "score": round(row.score, 2)})

    return {
        "seed": seed,
        "query": q,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(items) < total,
        "items": items,
    }


@router.get("/items/{story_id}/similar")
def similar_items(
    request: Request,
    story_id: str,
    seed: str = "",
    limit: int = 12,
    offset: int = 0,
):
    _session(request)
    limit, offset = _page_bounds(limit, offset)
    seed = seed or secrets.token_hex(8)

    with db.open_db(_settings(request).database_path) as connection:
        ranked, total = search.similar_page(
            connection, story_id, seed=seed, limit=limit, offset=offset
        )
        cards = story_repo.cards_by_ids(connection, [row.story_id for row in ranked])

    items = [
        {**_card(cards[row.story_id]), "similarity": round(row.score, 3)}
        for row in ranked
        if row.story_id in cards
    ]
    return {
        "seed": seed,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(items) < total,
        "items": items,
    }


@router.get("/magazines")
def magazines(request: Request):
    _session(request)
    with db.open_db(_settings(request).database_path) as connection:
        return {"magazines": story_repo.magazine_tree(connection)}


@router.get("/saved")
def saved_destinations(request: Request, story_id: str, spread_id: str = ""):
    _session(request)
    with db.open_db(_settings(request).database_path) as connection:
        items = collection_repo.saved_items(connection, story_id, spread_id or None)
    return {
        "items": items,
        "collection_ids": [item["collection_id"] for item in items],
    }


@router.get("/collections")
def list_collections(request: Request):
    _session(request)
    with db.open_db(_settings(request).database_path) as connection:
        return {"collections": collection_repo.list_with_metadata(connection)}


@router.post("/collections")
def create_collection(request: Request, payload: CreateCollection):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        try:
            row = collection_repo.create(connection, payload.name, payload.parent_id)
        except collection_repo.CollectionError as error:
            return _collection_error(error)
    return JSONResponse(
        {"id": int(row["id"]), "name": row["name"], "parent_id": row["parent_id"]},
        status_code=201,
    )


@router.patch("/collections/{collection_id}")
def rename_collection(request: Request, collection_id: int, payload: RenameCollection):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        try:
            row = collection_repo.rename(connection, collection_id, payload.name)
        except collection_repo.CollectionError as error:
            return _collection_error(error)
    return {"id": int(row["id"]), "name": row["name"], "parent_id": row["parent_id"]}


@router.delete("/collections/{collection_id}")
def delete_collection(request: Request, collection_id: int, confirm: str = ""):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        try:
            counts = collection_repo.subtree_counts(connection, collection_id)
            if confirm != "subtree":
                return JSONResponse(
                    {
                        "error": "Deleting a collection removes it and its subcollections",
                        "collections": counts["collections"],
                        "items": counts["items"],
                    },
                    status_code=409,
                )
            deleted = collection_repo.delete_subtree(connection, collection_id)
        except collection_repo.CollectionError as error:
            return _collection_error(error)
    return {"status": "deleted", **deleted}


@router.get("/collections/{collection_id}")
def collection_detail(request: Request, collection_id: int):
    _session(request)
    with db.open_db(_settings(request).database_path) as connection:
        collection = collection_repo.get(connection, collection_id)
        if collection is None:
            raise HTTPException(status_code=404, detail="Collection not found")
        counts = collection_repo.item_counts(connection)
        covers = collection_repo.cover_images(connection)
        return {
            "collection": {
                "id": int(collection["id"]),
                "name": collection["name"],
                "parent_id": collection["parent_id"],
            },
            "breadcrumb": [
                {"id": int(row["id"]), "name": row["name"]}
                for row in collection_repo.breadcrumb(connection, collection_id)
            ],
            "children": [
                {
                    "id": int(row["id"]),
                    "name": row["name"],
                    "item_count": counts.get(int(row["id"]), 0),
                    "covers": covers.get(int(row["id"]), []),
                }
                for row in collection_repo.children(connection, collection_id)
            ],
            "items": collection_repo.list_items(connection, collection_id),
        }


@router.post("/collections/{collection_id}/items")
def save_item(request: Request, collection_id: int, payload: SaveItem):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        try:
            item_id, created = collection_repo.save_item(
                connection, collection_id, payload.story_id, payload.spread_id
            )
        except collection_repo.CollectionError as error:
            return _collection_error(error)
    return JSONResponse({"item_id": item_id, "created": created}, status_code=201 if created else 200)


@router.delete("/collections/{collection_id}/items/{item_id}")
def remove_item(request: Request, collection_id: int, item_id: int):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        removed = collection_repo.remove_item(connection, collection_id, item_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Saved item not found")
    return {"status": "removed", "item_id": item_id}


@router.post("/collections/{collection_id}/items/reorder")
def reorder_items(request: Request, collection_id: int, payload: ReorderItems):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        try:
            collection_repo.reorder(connection, collection_id, payload.item_ids)
        except collection_repo.CollectionError as error:
            return _collection_error(error)
    return {"status": "reordered"}


@router.post("/collections/{collection_id}/items/transfer")
def transfer_items(request: Request, collection_id: int, payload: TransferItems):
    _mutation(request)
    with db.open_db(_settings(request).database_path) as connection:
        try:
            result = collection_repo.transfer(
                connection,
                collection_id,
                payload.target_id,
                payload.item_ids,
                mode=payload.mode,
            )
        except collection_repo.CollectionError as error:
            return _collection_error(error)
    return {"status": "transferred", **result}


@router.get("/collections/{collection_id}/export")
def export_collection(request: Request, collection_id: int):
    _session(request)
    settings = _settings(request)
    with db.open_db(settings.database_path) as connection:
        result = collection_archive(connection, settings, collection_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Collection not found")
    path, filename = result
    return FileResponse(
        path,
        media_type="application/zip",
        filename=filename,
        background=BackgroundTask(path.unlink, missing_ok=True),
        headers={"Cache-Control": "private, no-store"},
    )


@router.get("/items/{story_id}/download")
def download_story(request: Request, story_id: str):
    _session(request)
    settings = _settings(request)
    with db.open_db(settings.database_path) as connection:
        result = story_archive(connection, settings, story_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Story not found")
    path, filename = result
    return FileResponse(
        path,
        media_type="application/zip",
        filename=filename,
        background=BackgroundTask(path.unlink, missing_ok=True),
        headers={"Cache-Control": "private, no-store"},
    )
