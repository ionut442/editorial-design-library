"""Server-rendered pages: Explore, story details, My Library and collections."""

from __future__ import annotations

import json
import secrets

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app import APP_VERSION, auth, db
from app.config import APP_ROOT, Settings
from app.repositories import collections as collection_repo
from app.repositories import stories as story_repo
from app.services import search
from app.services.storage import Storage, StorageError, media_type_for

router = APIRouter()

PAGE_SIZE = 40
SIMILAR_SIZE = 12
EXPLORE_SEED_COOKIE = "edl_explore_seed"
SEED_COOKIE_MAX_AGE = 60 * 60 * 24 * 365

templates = Jinja2Templates(directory=str(APP_ROOT / "templates"))


def human_bytes(value: int | None) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def page_label(pages: list[int]) -> str:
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


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _guard(request: Request) -> RedirectResponse | None:
    if not _settings(request).auth_enabled:
        return None
    if not auth.is_authenticated(request):
        return RedirectResponse("/login", status_code=303)
    return None


def _page_response(request: Request, template: str, context: dict, status_code: int = 200):
    response = templates.TemplateResponse(
        request, template, context, status_code=status_code
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


def _shell(request: Request, **extra) -> dict:
    return {
        "csrf_token": auth.csrf_token(request),
        "app_env": _settings(request).app_env,
        "auth_enabled": _settings(request).auth_enabled,
        **extra,
    }


def _card_items(connection, ranked) -> list[dict]:
    cards = story_repo.cards_by_ids(connection, [row.story_id for row in ranked])
    return [
        {"card": cards[row.story_id], "score": row.score}
        for row in ranked
        if row.story_id in cards
    ]


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if not _settings(request).auth_enabled:
        return RedirectResponse("/", status_code=303)
    if auth.is_authenticated(request):
        return RedirectResponse("/", status_code=303)
    return _page_response(
        request,
        "login.html",
        {
            "csrf_token": auth.csrf_token(request),
            "error": None,
            "page": "login",
            "auth_enabled": True,
        },
    )


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    password: str = Form(""),
    csrf_token: str = Form(""),
):
    if not _settings(request).auth_enabled:
        return RedirectResponse("/", status_code=303)
    if not auth.verify_csrf(request, csrf_token):
        return _page_response(
            request,
            "login.html",
            {
                "csrf_token": auth.csrf_token(request),
                "error": "Your session expired. Try again.",
                "page": "login",
                "auth_enabled": True,
            },
            403,
        )
    if not auth.verify_password(password, _settings(request).password_hash or ""):
        return _page_response(
            request,
            "login.html",
            {
                "csrf_token": auth.csrf_token(request),
                "error": "Incorrect password.",
                "page": "login",
                "auth_enabled": True,
            },
            401,
        )
    auth.sign_in(request)
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(request: Request, csrf_token: str = Form("")):
    if not _settings(request).auth_enabled:
        return RedirectResponse("/", status_code=303)
    if not auth.is_authenticated(request):
        return RedirectResponse("/login", status_code=303)
    if not auth.verify_csrf(request, csrf_token):
        return RedirectResponse("/", status_code=303)
    auth.sign_out(request)
    return RedirectResponse("/login", status_code=303)


@router.get("/", response_class=HTMLResponse)
def explore(
    request: Request,
    q: str = "",
    seed: str = "",
    magazine: str = "",
    issue: str = "",
):
    redirect = _guard(request)
    if redirect is not None:
        return redirect

    # Keep the browse order stable across refreshes and Back: reuse the stored
    # seed unless the URL or the Shuffle button supplies a new one.
    seed = (
        seed
        or request.cookies.get(EXPLORE_SEED_COOKIE, "")
        or secrets.token_hex(8)
    )
    with db.open_db(_settings(request).database_path) as connection:
        ranked, total = search.search_library(
            connection,
            query=q,
            seed=seed,
            magazine=magazine or None,
            issue=issue or None,
            limit=PAGE_SIZE,
            offset=0,
        )
        items = _card_items(connection, ranked)
        magazines = story_repo.magazine_tree(connection)
        collections = collection_repo.list_with_metadata(connection)
        stats = story_repo.library_stats(connection)

    response = _page_response(
        request,
        "explore.html",
        _shell(
            request,
            page="explore",
            items=items,
            total=total,
            query=q,
            seed=seed,
            magazine=magazine,
            issue=issue,
            magazines=magazines,
            collections=collections,
            stats=stats,
            page_size=PAGE_SIZE,
        ),
    )
    if request.cookies.get(EXPLORE_SEED_COOKIE) != seed:
        response.set_cookie(
            EXPLORE_SEED_COOKIE,
            seed,
            max_age=SEED_COOKIE_MAX_AGE,
            path="/",
            samesite="lax",
        )
    return response


@router.get("/item/{story_id}", response_class=HTMLResponse)
def story_page(request: Request, story_id: str):
    redirect = _guard(request)
    if redirect is not None:
        return redirect

    # Similar layouts have no Shuffle control, so keep their order fixed per story.
    seed = f"similar:{story_id}"
    with db.open_db(_settings(request).database_path) as connection:
        story = story_repo.get_story(connection, story_id)
        if story is None:
            return _page_response(
                request, "not_found.html", _shell(request, page="not-found"), 404
            )
        spreads = []
        for row in story_repo.get_spreads(connection, story_id):
            spreads.append(
                {
                    "spread_id": row["spread_id"],
                    "position": row["position"],
                    "width": row["width"],
                    "height": row["height"],
                    "size_bytes": row["size_bytes"],
                    "sha256": row["sha256"],
                    "pages": json.loads(row["pages"]) if row["pages"] else [],
                }
            )
        keywords = story_repo.get_keywords(connection, story_id)
        ranked, similar_total = search.similar_page(
            connection, story_id, seed=seed, limit=SIMILAR_SIZE, offset=0
        )
        similar_items = _card_items(connection, ranked)
        collections = collection_repo.list_with_metadata(connection)

    return _page_response(
        request,
        "story.html",
        _shell(
            request,
            page="story",
            story=story,
            spreads=spreads,
            keywords=keywords,
            similar_items=similar_items,
            similar_total=similar_total,
            seed=seed,
            collections=collections,
        ),
    )


@router.get("/collections", response_class=HTMLResponse)
def collections_page(request: Request):
    redirect = _guard(request)
    if redirect is not None:
        return redirect

    with db.open_db(_settings(request).database_path) as connection:
        collections = collection_repo.list_with_metadata(connection)
        roots = [row for row in collections if row["parent_id"] is None]

    return _page_response(
        request,
        "collections.html",
        _shell(request, page="library", collections=collections, roots=roots),
    )


@router.get("/collections/{collection_id}", response_class=HTMLResponse)
def collection_page(request: Request, collection_id: int, q: str = ""):
    redirect = _guard(request)
    if redirect is not None:
        return redirect

    with db.open_db(_settings(request).database_path) as connection:
        collection = collection_repo.get(connection, collection_id)
        if collection is None:
            return _page_response(
                request, "not_found.html", _shell(request, page="not-found"), 404
            )
        breadcrumb = collection_repo.breadcrumb(connection, collection_id)
        children = collection_repo.children(connection, collection_id)
        counts = collection_repo.item_counts(connection)
        covers = collection_repo.cover_images(connection)
        items = collection_repo.list_items(connection, collection_id)
        if q:
            story_ids = {item["story_id"] for item in items}
            documents = [
                document
                for document in search.load_documents(connection)
                if document.story_id in story_ids
            ]
            ranked = search.rank(documents, search.parse_query(q), seed="collection")
            order = {row.story_id: index for index, row in enumerate(ranked)}
            items.sort(
                key=lambda item: (order.get(item["story_id"], len(order)), item["sort_order"])
            )
        collections = collection_repo.list_with_metadata(connection)

    return _page_response(
        request,
        "collection.html",
        _shell(
            request,
            page="collection",
            collection=collection,
            breadcrumb=breadcrumb,
            children=children,
            counts=counts,
            covers=covers,
            items=items,
            collections=collections,
            query=q,
        ),
    )


@router.get("/files/{story_id}/{spread_id}")
def serve_spread(request: Request, story_id: str, spread_id: str):
    """Private, revision-aware image delivery: authentication precedes bytes."""
    settings = _settings(request)
    if settings.auth_enabled and not auth.is_authenticated(request):
        raise HTTPException(status_code=401, detail="Sign in first")
    with db.open_db(settings.database_path) as connection:
        row = story_repo.get_spread(connection, story_id, spread_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        path = Storage(settings).path_for(row["storage_key"])
    except StorageError:
        raise HTTPException(status_code=404, detail="Not found")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Not found")

    return FileResponse(
        path,
        media_type=media_type_for(row["storage_key"]),
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "ETag": f'"{row["sha256"]}"',
        },
    )
