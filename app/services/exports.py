"""ZIP exports for a whole story or a collection.

Archives are built in the staging directory and removed after the response is
sent. Images are copied as stored (no re-encoding), named from stable identifiers
so archive paths cannot collide, and the manifest records anything missing.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
import zipfile
from pathlib import Path
from typing import Any

from app import db
from app.config import Settings
from app.repositories import collections as collection_repo
from app.repositories import stories as story_repo
from app.services.storage import Storage, StorageError
from app.services.text import slugify

MANIFEST_NAME = "manifest.json"


def _export_path(settings: Settings) -> Path:
    directory = settings.media_dir / "staging"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"export-{uuid.uuid4().hex}.zip"


def _safe_segment(value: str, fallback: str) -> str:
    segment = slugify(value, fallback=fallback)
    return segment[:60] or fallback


def _id_segment(value: str, fallback: str) -> str:
    """Keep stable ids readable and reversible, allowing only safe characters."""
    segment = "".join(
        character if character.isalnum() or character in "._-" else "-"
        for character in value
    ).strip("-._")
    return segment[:100] or fallback


def _archive_name(
    magazine: str, issue: str, story_id: str, position: int, spread_id: str
) -> str:
    return (
        f"{_safe_segment(magazine, 'magazine')}/"
        f"{_safe_segment(issue, 'issue')}/"
        f"{_id_segment(story_id, 'story')}/"
        f"{position:02d}-{_id_segment(spread_id, 'spread')}.avif"
    )


def _add_file(
    archive: zipfile.ZipFile,
    settings: Settings,
    storage_key: str,
    arcname: str,
    entry: dict[str, Any],
) -> bool:
    try:
        path = Storage(settings).path_for(storage_key)
    except StorageError:
        entry["missing"] = True
        return False
    if not path.is_file():
        entry["missing"] = True
        return False
    archive.write(path, arcname, compress_type=zipfile.ZIP_STORED)
    entry["file"] = arcname
    return True


def story_archive(
    connection: sqlite3.Connection, settings: Settings, story_id: str
) -> tuple[Path, str] | None:
    story = story_repo.get_story(connection, story_id)
    if story is None:
        return None
    spreads = story_repo.get_spreads(connection, story_id)
    if not spreads:
        return None

    target = _export_path(settings)
    manifest: dict[str, Any] = {
        "kind": "story",
        "generated_at": db.utc_now(),
        "story": {
            "id": story["id"],
            "title": story["title"],
            "magazine": story["magazine"],
            "issue": story["issue"],
            "summary": story["summary"],
            "byline": story["byline"],
            "section": story["section"],
        },
        "spreads": [],
    }

    with zipfile.ZipFile(target, "w") as archive:
        for spread in spreads:
            entry: dict[str, Any] = {
                "id": spread["spread_id"],
                "position": spread["position"],
                "pages": json.loads(spread["pages"]) if spread["pages"] else [],
                "width": spread["width"],
                "height": spread["height"],
                "sha256": spread["sha256"],
            }
            arcname = _archive_name(
                story["magazine"],
                story["issue"],
                story["id"],
                spread["position"],
                spread["spread_id"],
            )
            _add_file(archive, settings, spread["storage_key"], arcname, entry)
            manifest["spreads"].append(entry)
        archive.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2))

    filename = f"{_id_segment(story_id, 'story')}.zip"
    return target, filename


def collection_archive(
    connection: sqlite3.Connection, settings: Settings, collection_id: int
) -> tuple[Path, str] | None:
    collection = collection_repo.get(connection, collection_id)
    if collection is None:
        return None

    breadcrumb = collection_repo.breadcrumb(connection, collection_id)
    items = collection_repo.list_items(connection, collection_id)
    target = _export_path(settings)

    manifest: dict[str, Any] = {
        "kind": "collection",
        "generated_at": db.utc_now(),
        "collection": {
            "id": int(collection["id"]),
            "name": collection["name"],
            "path": [row["name"] for row in breadcrumb],
        },
        "items": [],
    }

    with zipfile.ZipFile(target, "w") as archive:
        for item in items:
            entry: dict[str, Any] = {
                "item_id": item["item_id"],
                "story_id": item["story_id"],
                "spread_id": item["spread_id"],
                "title": item["title"],
                "missing": item["missing"],
            }
            if item["missing"]:
                manifest["items"].append(entry)
                continue

            spread_id = item["spread_id"]
            row = connection.execute(
                """
                SELECT sp.storage_key, sp.position, i.label AS issue, m.name AS magazine
                FROM spreads sp
                JOIN stories s ON s.id = sp.story_id
                JOIN issues i ON i.id = s.issue_id
                JOIN magazines m ON m.id = i.magazine_id
                WHERE sp.story_id = ? AND sp.spread_id = ? AND sp.deleted_at IS NULL
                """,
                (item["story_id"], spread_id),
            ).fetchone() if spread_id else connection.execute(
                """
                SELECT sp.storage_key, sp.position, i.label AS issue, m.name AS magazine
                FROM spreads sp
                JOIN stories s ON s.id = sp.story_id
                JOIN issues i ON i.id = s.issue_id
                JOIN magazines m ON m.id = i.magazine_id
                WHERE sp.story_id = ? AND sp.deleted_at IS NULL
                ORDER BY sp.position LIMIT 1
                """,
                (item["story_id"],),
            ).fetchone()

            if row is None:
                entry["missing"] = True
                manifest["items"].append(entry)
                continue

            entry["spread_id"] = spread_id or f"first-{row['position']:02d}"
            arcname = _archive_name(
                row["magazine"],
                row["issue"],
                item["story_id"],
                row["position"],
                entry["spread_id"],
            )
            _add_file(archive, settings, row["storage_key"], arcname, entry)
            manifest["items"].append(entry)

        archive.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2))

    filename = f"{_safe_segment(collection['name'], 'collection')}.zip"
    return target, filename
