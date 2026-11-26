"""SQL for stories, spreads and their keywords.

All statements use bound parameters and run inside an explicit transaction when
they write. Rows are tombstoned rather than deleted so saved collection
references keep pointing at the identity they were saved from.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Sequence

from app import db
from app.models import StorySpec

CARD_QUERY = """
SELECT s.id, s.title, s.revision, s.updated_at,
       i.label AS issue, m.name AS magazine,
       (SELECT COUNT(*) FROM spreads sp
         WHERE sp.story_id = s.id AND sp.deleted_at IS NULL) AS spread_count,
       fs.spread_id AS first_spread_id, fs.width AS width, fs.height AS height
FROM stories s
JOIN issues i ON i.id = s.issue_id
JOIN magazines m ON m.id = i.magazine_id
LEFT JOIN spreads fs
       ON fs.story_id = s.id
      AND fs.deleted_at IS NULL
      AND fs.position = (
            SELECT MIN(position) FROM spreads
            WHERE story_id = s.id AND deleted_at IS NULL
          )
WHERE s.deleted_at IS NULL
"""


def _ensure_magazine(
    connection: sqlite3.Connection, name: str, slug: str, now: str
) -> int:
    row = connection.execute(
        "SELECT id FROM magazines WHERE slug = ?", (slug,)
    ).fetchone()
    if row is not None:
        return int(row["id"])
    cursor = connection.execute(
        "INSERT INTO magazines (name, slug, created_at) VALUES (?, ?, ?)",
        (name, slug, now),
    )
    return int(cursor.lastrowid or 0)


def _ensure_issue(
    connection: sqlite3.Connection, magazine_id: int, label: str, issue_key: str, now: str
) -> int:
    row = connection.execute(
        "SELECT id FROM issues WHERE magazine_id = ? AND issue_key = ?",
        (magazine_id, issue_key),
    ).fetchone()
    if row is not None:
        return int(row["id"])
    cursor = connection.execute(
        "INSERT INTO issues (magazine_id, label, issue_key, created_at) VALUES (?, ?, ?, ?)",
        (magazine_id, label, issue_key, now),
    )
    return int(cursor.lastrowid or 0)


def upsert_story(connection: sqlite3.Connection, spec: StorySpec) -> tuple[str, int]:
    """Insert, update or no-op one story. Returns (status, revision)."""
    with db.transaction(connection):
        now = db.utc_now()
        magazine_id = _ensure_magazine(connection, spec.magazine, spec.magazine_slug, now)
        issue_id = _ensure_issue(connection, magazine_id, spec.issue, spec.issue_key, now)

        row = connection.execute(
            "SELECT content_hash, revision, deleted_at FROM stories WHERE id = ?",
            (spec.story_id,),
        ).fetchone()

        if row is not None and row["deleted_at"] is None and row["content_hash"] == spec.content_hash:
            return "unchanged", int(row["revision"])

        if row is None:
            status = "added"
            revision = 1
            connection.execute(
                """
                INSERT INTO stories (
                    id, issue_id, title, summary, byline, section,
                    content_hash, revision, created_at, updated_at, deleted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    spec.story_id,
                    issue_id,
                    spec.title,
                    spec.summary,
                    spec.byline,
                    spec.section,
                    spec.content_hash,
                    revision,
                    now,
                    now,
                ),
            )
        else:
            status = "updated"
            revision = int(row["revision"]) + 1
            connection.execute(
                """
                UPDATE stories
                SET issue_id = ?, title = ?, summary = ?, byline = ?, section = ?,
                    content_hash = ?, revision = ?, updated_at = ?, deleted_at = NULL
                WHERE id = ?
                """,
                (
                    issue_id,
                    spec.title,
                    spec.summary,
                    spec.byline,
                    spec.section,
                    spec.content_hash,
                    revision,
                    now,
                    spec.story_id,
                ),
            )

        # Tombstone current spreads first: a position swap must not collide with
        # the partial unique index on active positions.
        connection.execute(
            "UPDATE spreads SET deleted_at = ? WHERE story_id = ? AND deleted_at IS NULL",
            (now, spec.story_id),
        )

        for spread in spec.spreads:
            pages = json.dumps(list(spread.pages)) if spread.pages else None
            connection.execute(
                """
                INSERT INTO spreads (
                    story_id, spread_id, position, storage_key, sha256,
                    width, height, size_bytes, pages, created_at, updated_at, deleted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                ON CONFLICT (story_id, spread_id) DO UPDATE SET
                    position = excluded.position,
                    storage_key = excluded.storage_key,
                    sha256 = excluded.sha256,
                    width = excluded.width,
                    height = excluded.height,
                    size_bytes = excluded.size_bytes,
                    pages = excluded.pages,
                    updated_at = excluded.updated_at,
                    deleted_at = NULL
                """,
                (
                    spec.story_id,
                    spread.spread_id,
                    spread.position,
                    spread.image.storage_key,
                    spread.image.sha256,
                    spread.image.width,
                    spread.image.height,
                    spread.image.size_bytes,
                    pages,
                    now,
                    now,
                ),
            )

        connection.execute(
            "DELETE FROM story_keywords WHERE story_id = ?", (spec.story_id,)
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO story_keywords (story_id, category, term, original)
            VALUES (?, ?, ?, ?)
            """,
            [
                (spec.story_id, keyword.category, keyword.term, keyword.original)
                for keyword in spec.keywords
            ],
        )

        return status, revision


def tombstone_story(connection: sqlite3.Connection, story_id: str) -> tuple[str, int]:
    """Mark a story and its active spreads deleted. Returns (status, spread count)."""
    with db.transaction(connection):
        row = connection.execute(
            "SELECT deleted_at FROM stories WHERE id = ?", (story_id,)
        ).fetchone()
        if row is None:
            return "missing", 0
        if row["deleted_at"] is not None:
            return "already_deleted", 0

        now = db.utc_now()
        cursor = connection.execute(
            "UPDATE spreads SET deleted_at = ? WHERE story_id = ? AND deleted_at IS NULL",
            (now, story_id),
        )
        connection.execute(
            """
            UPDATE stories
            SET deleted_at = ?, updated_at = ?, revision = revision + 1
            WHERE id = ?
            """,
            (now, now, story_id),
        )
        return "deleted", int(cursor.rowcount)


def list_versions(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every known story, including tombstoned ones, for incremental uploads."""
    return connection.execute(
        """
        SELECT id, content_hash, revision, updated_at, deleted_at
        FROM stories
        ORDER BY id
        """
    ).fetchall()


def list_cards(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """One row per active story, with its first ordered spread as the card image."""
    return connection.execute(
        CARD_QUERY + " ORDER BY s.created_at DESC, s.id"
    ).fetchall()


def cards_by_ids(
    connection: sqlite3.Connection, story_ids: Sequence[str]
) -> dict[str, sqlite3.Row]:
    """Cards for a set of ids, keyed by id, so callers keep their own order."""
    if not story_ids:
        return {}
    placeholders = ",".join("?" for _ in story_ids)
    rows = connection.execute(
        CARD_QUERY + f" AND s.id IN ({placeholders})", tuple(story_ids)
    ).fetchall()
    return {row["id"]: row for row in rows}


def get_story(connection: sqlite3.Connection, story_id: str) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT s.id, s.title, s.summary, s.byline, s.section, s.revision,
               s.created_at, s.updated_at, i.label AS issue, i.issue_key,
               m.name AS magazine, m.slug AS magazine_slug
        FROM stories s
        JOIN issues i ON i.id = s.issue_id
        JOIN magazines m ON m.id = i.magazine_id
        WHERE s.id = ? AND s.deleted_at IS NULL
        """,
        (story_id,),
    ).fetchone()


def get_spreads(connection: sqlite3.Connection, story_id: str) -> list[sqlite3.Row]:
    return connection.execute(
        """
        SELECT spread_id, position, storage_key, sha256, width, height, size_bytes, pages
        FROM spreads
        WHERE story_id = ? AND deleted_at IS NULL
        ORDER BY position
        """,
        (story_id,),
    ).fetchall()


def get_keywords(connection: sqlite3.Connection, story_id: str) -> list[sqlite3.Row]:
    return connection.execute(
        """
        SELECT category, term, original
        FROM story_keywords
        WHERE story_id = ?
        ORDER BY category, original
        """,
        (story_id,),
    ).fetchall()


def get_spread(
    connection: sqlite3.Connection, story_id: str, spread_id: str
) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT sp.storage_key, sp.sha256, sp.width, sp.height
        FROM spreads sp
        JOIN stories s ON s.id = sp.story_id
        WHERE sp.story_id = ? AND sp.spread_id = ?
          AND sp.deleted_at IS NULL AND s.deleted_at IS NULL
        """,
        (story_id, spread_id),
    ).fetchone()


def library_stats(connection: sqlite3.Connection) -> sqlite3.Row:
    return connection.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM stories WHERE deleted_at IS NULL) AS stories,
            (SELECT COUNT(*) FROM spreads WHERE deleted_at IS NULL) AS spreads,
            (SELECT COALESCE(SUM(size_bytes), 0) FROM spreads
              WHERE deleted_at IS NULL) AS image_bytes
        """
    ).fetchone()


def magazine_tree(connection: sqlite3.Connection) -> list[dict]:
    """Magazines and issues that currently have at least one active story."""
    rows = connection.execute(
        """
        SELECT m.name, m.slug, i.label, i.issue_key
        FROM magazines m
        JOIN issues i ON i.magazine_id = m.id
        WHERE EXISTS (
            SELECT 1 FROM stories s
            WHERE s.issue_id = i.id AND s.deleted_at IS NULL
        )
        ORDER BY m.name, i.label
        """
    ).fetchall()

    magazines: dict[str, dict] = {}
    for row in rows:
        magazine = magazines.setdefault(
            row["slug"], {"name": row["name"], "slug": row["slug"], "issues": []}
        )
        magazine["issues"].append({"label": row["label"], "key": row["issue_key"]})
    return list(magazines.values())
