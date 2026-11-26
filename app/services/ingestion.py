"""Story ingestion: validation, staging, hashing and publication.

The flow is validate -> store files -> compute the content hash -> commit the
database transaction. Nothing is published until every declared file exists and
validates, so a failed upload leaves the previous revision of the story intact.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Sequence

from fastapi import UploadFile

from app import db
from app.config import Settings
from app.models import IngestionResult, Keyword, SpreadSpec, StorySpec
from app.repositories import stories as story_repo
from app.services.hashing import content_hash
from app.services.storage import Storage, StorageError
from app.services.text import normalise_term, slugify

logger = logging.getLogger("edl.ingestion")

ID_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9._-]{0,98}[a-z0-9])?$")
MAX_TEXT = 300
MAX_LONG_TEXT = 4000
MAX_PAGES_PER_SPREAD = 20
MAX_KEYWORD_CATEGORIES = 50
MAX_KEYWORDS_PER_CATEGORY = 100
MAX_KEYWORDS_TOTAL = 400


class IngestionError(Exception):
    """A rejected upload; the message is safe to return to the client."""

    def __init__(self, message: str, status_code: int = 422, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


def _text(
    payload: dict[str, Any], field: str, *, required: bool, limit: int = MAX_TEXT
) -> str | None:
    value = payload.get(field)
    if value is None:
        if required:
            raise IngestionError(f"{field} is required", field=field)
        return None
    if not isinstance(value, str):
        raise IngestionError(f"{field} must be a string", field=field)
    value = value.strip()
    if not value:
        if required:
            raise IngestionError(f"{field} must not be empty", field=field)
        return None
    if len(value) > limit:
        raise IngestionError(
            f"{field} is longer than {limit} characters", field=field
        )
    return value


def safe_filename(name: str | None) -> str:
    """Accept a plain file name only; no directories, no traversal."""
    candidate = (name or "").strip()
    if (
        not candidate
        or candidate in {".", ".."}
        or "/" in candidate
        or "\\" in candidate
        or "\x00" in candidate
        or len(candidate) > 200
    ):
        raise IngestionError(f"Unsafe file name: {name!r}", field="file")
    return candidate


def parse_metadata(raw_text: str, *, max_spreads: int) -> dict[str, Any]:
    """Validate and normalise the `metadata` part of an upload."""
    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise IngestionError(f"metadata is not valid JSON: {exc.msg}") from exc
    if not isinstance(raw, dict):
        raise IngestionError("metadata must be a JSON object")

    if raw.get("schema_version", 1) != 1:
        raise IngestionError("schema_version must be 1", field="schema_version")

    story_id = _text(raw, "id", required=True) or ""
    if not ID_PATTERN.match(story_id):
        raise IngestionError(
            "id must be lowercase letters, digits, '.', '_' or '-' (max 100 chars)",
            field="id",
        )

    magazine = _text(raw, "magazine", required=True) or ""
    issue = _text(raw, "issue", required=True) or ""
    title = _text(raw, "title", required=True) or ""
    summary = _text(raw, "summary", required=False, limit=MAX_LONG_TEXT)
    byline = _text(raw, "byline", required=False)
    section = _text(raw, "section", required=False)

    spreads_raw = raw.get("spreads")
    if not isinstance(spreads_raw, list) or not spreads_raw:
        raise IngestionError("spreads must be a non-empty list", field="spreads")
    if len(spreads_raw) > max_spreads:
        raise IngestionError(
            f"A story may contain at most {max_spreads} spreads", 413, field="spreads"
        )

    spreads: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    for index, entry in enumerate(spreads_raw):
        if not isinstance(entry, dict):
            raise IngestionError(f"spreads[{index}] must be an object", field="spreads")

        spread_id = str(entry.get("id") or "").strip()
        if not ID_PATTERN.match(spread_id):
            raise IngestionError(
                f"spreads[{index}].id is not a valid identifier", field="spreads"
            )
        if spread_id in seen_ids:
            raise IngestionError(f"Duplicate spread id {spread_id!r}", field="spreads")
        seen_ids.add(spread_id)

        order = entry.get("order", index + 1)
        if isinstance(order, bool) or not isinstance(order, int) or order < 1:
            raise IngestionError(
                f"spreads[{index}].order must be a positive integer", field="spreads"
            )

        filename = safe_filename(str(entry.get("file") or ""))
        if filename in seen_files:
            raise IngestionError(f"Duplicate file name {filename!r}", field="spreads")
        seen_files.add(filename)

        pages_raw = entry.get("pages") or []
        if not isinstance(pages_raw, list) or len(pages_raw) > MAX_PAGES_PER_SPREAD:
            raise IngestionError(
                f"spreads[{index}].pages must be a list of at most "
                f"{MAX_PAGES_PER_SPREAD} page numbers",
                field="spreads",
            )
        pages: list[int] = []
        for page in pages_raw:
            if isinstance(page, bool) or not isinstance(page, int) or not 0 <= page <= 9999:
                raise IngestionError(
                    f"spreads[{index}].pages contains an invalid page number",
                    field="spreads",
                )
            pages.append(page)

        spreads.append(
            {"id": spread_id, "order": order, "file": filename, "pages": pages}
        )

    orders = sorted(spread["order"] for spread in spreads)
    if orders != list(range(1, len(spreads) + 1)):
        raise IngestionError(
            "spread order values must be unique and contiguous from 1", field="spreads"
        )

    keywords_raw = raw.get("keywords") or {}
    if not isinstance(keywords_raw, dict):
        raise IngestionError("keywords must be an object of category -> list", field="keywords")
    if len(keywords_raw) > MAX_KEYWORD_CATEGORIES:
        raise IngestionError(
            f"At most {MAX_KEYWORD_CATEGORIES} keyword categories are allowed",
            field="keywords",
        )

    keywords: dict[str, list[str]] = {}
    total_terms = 0
    for category, terms in keywords_raw.items():
        category_key = slugify(str(category))
        if not isinstance(terms, list):
            raise IngestionError(
                f"keywords.{category} must be a list of terms", field="keywords"
            )
        if len(terms) > MAX_KEYWORDS_PER_CATEGORY:
            raise IngestionError(
                f"keywords.{category} has more than {MAX_KEYWORDS_PER_CATEGORY} terms",
                field="keywords",
            )
        cleaned: list[str] = []
        for term in terms:
            if not isinstance(term, str):
                raise IngestionError(
                    f"keywords.{category} contains a non-string term", field="keywords"
                )
            stripped = term.strip()
            if not stripped:
                continue
            if len(stripped) > MAX_TEXT:
                raise IngestionError(
                    f"keywords.{category} contains a term longer than {MAX_TEXT} characters",
                    field="keywords",
                )
            cleaned.append(stripped)
        total_terms += len(cleaned)
        if total_terms > MAX_KEYWORDS_TOTAL:
            raise IngestionError(
                f"A story may have at most {MAX_KEYWORDS_TOTAL} keywords",
                field="keywords",
            )
        if cleaned:
            keywords.setdefault(category_key, []).extend(cleaned)

    return {
        "schema_version": 1,
        "id": story_id,
        "magazine": magazine,
        "issue": issue,
        "title": title,
        "summary": summary,
        "byline": byline,
        "section": section,
        "spreads": spreads,
        "keywords": keywords,
    }


def _keyword_objects(keywords: dict[str, list[str]]) -> tuple[Keyword, ...]:
    """Deduplicate normalised terms within each category."""
    unique: dict[tuple[str, str], Keyword] = {}
    for category in sorted(keywords):
        for term in keywords[category]:
            normalised = normalise_term(term)
            if not normalised:
                continue
            unique.setdefault(
                (category, normalised),
                Keyword(category=category, term=normalised, original=term),
            )
    return tuple(unique.values())


async def ingest_story(
    settings: Settings, metadata_text: str, uploads: Sequence[UploadFile]
) -> IngestionResult:
    """Validate, store and publish one story. Idempotent for identical content."""
    raw = parse_metadata(metadata_text, max_spreads=settings.max_spreads)

    by_name: dict[str, UploadFile] = {}
    for upload in uploads:
        name = safe_filename(upload.filename)
        if name in by_name:
            raise IngestionError(f"Duplicate upload for {name!r}", field="file")
        by_name[name] = upload

    declared = {spread["file"] for spread in raw["spreads"]}
    missing = sorted(declared - by_name.keys())
    if missing:
        raise IngestionError(
            f"Missing spread files: {', '.join(missing)}", field="file"
        )
    extra = sorted(by_name.keys() - declared)
    if extra:
        raise IngestionError(
            f"Undeclared files: {', '.join(extra)}", field="file"
        )

    storage = Storage(settings)
    spreads: list[SpreadSpec] = []
    total_bytes = 0
    for entry in raw["spreads"]:
        try:
            image = await storage.store_upload(by_name[entry["file"]])
        except StorageError as exc:
            raise IngestionError(
                f"{entry['file']}: {exc.message}", exc.status_code, field="file"
            ) from exc
        total_bytes += image.size_bytes
        if total_bytes > settings.max_story_bytes:
            raise IngestionError(
                f"A story may not exceed {settings.max_story_bytes} bytes of images",
                413,
            )
        spreads.append(
            SpreadSpec(
                spread_id=entry["id"],
                position=entry["order"],
                pages=tuple(entry["pages"]),
                image=image,
            )
        )

    digest = content_hash(
        raw, [(spread.spread_id, spread.image.sha256) for spread in spreads]
    )
    spec = StorySpec(
        story_id=raw["id"],
        magazine=raw["magazine"],
        magazine_slug=slugify(raw["magazine"]),
        issue=raw["issue"],
        issue_key=slugify(raw["issue"]),
        title=raw["title"],
        summary=raw["summary"],
        byline=raw["byline"],
        section=raw["section"],
        keywords=_keyword_objects(raw["keywords"]),
        spreads=tuple(spreads),
        content_hash=digest,
    )

    with db.open_db(settings.database_path) as connection:
        status, revision = story_repo.upsert_story(connection, spec)

    logger.info(
        "Ingestion %s %s (revision %s, %s spreads, hash %s)",
        status,
        spec.story_id,
        revision,
        spec.spread_count,
        digest,
    )
    return IngestionResult(
        status=status,
        story_id=spec.story_id,
        revision=revision,
        content_hash=digest,
        spread_count=spec.spread_count,
    )
