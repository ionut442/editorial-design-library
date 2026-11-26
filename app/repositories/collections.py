"""SQL for collections and saved items.

A saved item is either a whole story (`spread_id` NULL) or one specific spread.
Items reference story/spread identities, never positions, so reordering a story
or replacing its images keeps every saved reference pointing at the same thing.
Deleting a collection deletes only the collection and its saved references; the
source library and its images are never touched.
"""

from __future__ import annotations

import sqlite3
from typing import Iterable, Sequence

from app import db

MAX_NAME = 100
MAX_DEPTH = 8


class CollectionError(Exception):
    """A rejected collection operation; the message is safe for the client."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def clean_name(name: str | None) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise CollectionError("A collection needs a name")
    if len(cleaned) > MAX_NAME:
        raise CollectionError(f"Names are limited to {MAX_NAME} characters")
    return cleaned


def _name_key(name: str) -> str:
    return name.strip().casefold()


def get(connection: sqlite3.Connection, collection_id: int) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT id, parent_id, name, sort_order, created_at, updated_at FROM collections WHERE id = ?",
        (collection_id,),
    ).fetchone()


def all_collections(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    return connection.execute(
        "SELECT id, parent_id, name, sort_order FROM collections ORDER BY sort_order, name"
    ).fetchall()


def children(
    connection: sqlite3.Connection, parent_id: int | None
) -> list[sqlite3.Row]:
    return connection.execute(
        """
        SELECT id, parent_id, name, sort_order FROM collections
        WHERE COALESCE(parent_id, 0) = COALESCE(?, 0)
        ORDER BY sort_order, name
        """,
        (parent_id,),
    ).fetchall()


def breadcrumb(connection: sqlite3.Connection, collection_id: int) -> list[sqlite3.Row]:
    """Root-to-current chain, walking parents with a depth guard."""
    chain: list[sqlite3.Row] = []
    current: int | None = collection_id
    seen: set[int] = set()
    while current is not None and current not in seen:
        seen.add(current)
        row = get(connection, current)
        if row is None:
            break
        chain.append(row)
        current = row["parent_id"]
    return list(reversed(chain))


def _depth(connection: sqlite3.Connection, collection_id: int | None) -> int:
    return len(breadcrumb(connection, collection_id)) if collection_id else 0


def create(
    connection: sqlite3.Connection, name: str, parent_id: int | None = None
) -> sqlite3.Row:
    cleaned = clean_name(name)
    with db.transaction(connection):
        if parent_id is not None and get(connection, parent_id) is None:
            raise CollectionError("Parent collection not found", 404)
        if _depth(connection, parent_id) >= MAX_DEPTH:
            raise CollectionError(f"Collections nest at most {MAX_DEPTH} levels deep")
        duplicate = connection.execute(
            """
            SELECT id FROM collections
            WHERE COALESCE(parent_id, 0) = COALESCE(?, 0) AND name_key = ?
            """,
            (parent_id, _name_key(cleaned)),
        ).fetchone()
        if duplicate is not None:
            raise CollectionError("A collection with that name already exists here", 409)

        now = db.utc_now()
        next_order = connection.execute(
            """
            SELECT COALESCE(MAX(sort_order), 0) + 1 AS next FROM collections
            WHERE COALESCE(parent_id, 0) = COALESCE(?, 0)
            """,
            (parent_id,),
        ).fetchone()["next"]
        cursor = connection.execute(
            """
            INSERT INTO collections (parent_id, name, name_key, sort_order, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (parent_id, cleaned, _name_key(cleaned), next_order, now, now),
        )
        created = get(connection, int(cursor.lastrowid or 0))
        assert created is not None
        return created


def rename(connection: sqlite3.Connection, collection_id: int, name: str) -> sqlite3.Row:
    cleaned = clean_name(name)
    with db.transaction(connection):
        current = get(connection, collection_id)
        if current is None:
            raise CollectionError("Collection not found", 404)
        duplicate = connection.execute(
            """
            SELECT id FROM collections
            WHERE COALESCE(parent_id, 0) = COALESCE(?, 0) AND name_key = ? AND id <> ?
            """,
            (current["parent_id"], _name_key(cleaned), collection_id),
        ).fetchone()
        if duplicate is not None:
            raise CollectionError("A collection with that name already exists here", 409)
        connection.execute(
            "UPDATE collections SET name = ?, name_key = ?, updated_at = ? WHERE id = ?",
            (cleaned, _name_key(cleaned), db.utc_now(), collection_id),
        )
        renamed = get(connection, collection_id)
        assert renamed is not None
        return renamed


def subtree(connection: sqlite3.Connection, collection_id: int) -> list[sqlite3.Row]:
    return connection.execute(
        """
        WITH RECURSIVE tree(id, name, parent_id, depth) AS (
            SELECT id, name, parent_id, 0 FROM collections WHERE id = ?
            UNION ALL
            SELECT c.id, c.name, c.parent_id, tree.depth + 1
            FROM collections c JOIN tree ON c.parent_id = tree.id
        )
        SELECT id, name, parent_id, depth FROM tree ORDER BY depth, name
        """,
        (collection_id,),
    ).fetchall()


def subtree_counts(connection: sqlite3.Connection, collection_id: int) -> dict[str, int]:
    ids = [row["id"] for row in subtree(connection, collection_id)]
    if not ids:
        return {"collections": 0, "items": 0}
    placeholders = ",".join("?" for _ in ids)
    items = connection.execute(
        f"SELECT COUNT(*) AS total FROM collection_items WHERE collection_id IN ({placeholders})",
        tuple(ids),
    ).fetchone()["total"]
    return {"collections": len(ids), "items": int(items)}


def delete_subtree(connection: sqlite3.Connection, collection_id: int) -> dict[str, int]:
    """Delete a collection and its subcollections with their saved references."""
    with db.transaction(connection):
        if get(connection, collection_id) is None:
            raise CollectionError("Collection not found", 404)
        rows = subtree(connection, collection_id)
        counts = subtree_counts(connection, collection_id)
        ids = [row["id"] for row in rows]
        placeholders = ",".join("?" for _ in ids)
        connection.execute(
            f"DELETE FROM collection_items WHERE collection_id IN ({placeholders})",
            tuple(ids),
        )
        for row in sorted(rows, key=lambda item: item["depth"], reverse=True):
            connection.execute("DELETE FROM collections WHERE id = ?", (row["id"],))
        return counts


ITEM_QUERY = """
SELECT ci.id AS item_id, ci.collection_id, ci.story_id, ci.spread_id,
       ci.sort_order, ci.added_at, s.title, s.deleted_at AS story_deleted,
       sp.width AS spread_width, sp.height AS spread_height, sp.position AS spread_position,
       fs.spread_id AS first_spread_id, fs.position AS first_position,
       fs.width AS first_width, fs.height AS first_height
FROM collection_items ci
JOIN stories s ON s.id = ci.story_id
LEFT JOIN spreads sp
       ON sp.story_id = ci.story_id AND sp.spread_id = ci.spread_id
      AND sp.deleted_at IS NULL
LEFT JOIN spreads fs
       ON fs.story_id = s.id AND fs.deleted_at IS NULL
      AND fs.position = (
            SELECT MIN(position) FROM spreads
            WHERE story_id = s.id AND deleted_at IS NULL
          )
WHERE ci.collection_id = ?
ORDER BY ci.sort_order, ci.id
"""


def list_items(connection: sqlite3.Connection, collection_id: int) -> list[dict]:
    rows = connection.execute(ITEM_QUERY, (collection_id,)).fetchall()
    items = []
    for row in rows:
        image_spread = row["spread_id"] or row["first_spread_id"]
        missing = (
            row["story_deleted"] is not None
            or row["first_spread_id"] is None
            or (row["spread_id"] is not None and row["spread_width"] is None)
        )
        items.append(
            {
                "item_id": row["item_id"],
                "collection_id": row["collection_id"],
                "story_id": row["story_id"],
                "spread_id": row["spread_id"],
                "sort_order": row["sort_order"],
                "added_at": row["added_at"],
                "title": row["title"],
                "missing": missing,
                "image_url": (
                    f"/files/{row['story_id']}/{image_spread}"
                    if image_spread and not missing
                    else None
                ),
                "width": row["spread_width"] or row["first_width"],
                "height": row["spread_height"] or row["first_height"],
                "story_url": f"/item/{row['story_id']}",
            }
        )
    return items


def _next_item_order(connection: sqlite3.Connection, collection_id: int) -> int:
    return connection.execute(
        "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next FROM collection_items WHERE collection_id = ?",
        (collection_id,),
    ).fetchone()["next"]


def save_item(
    connection: sqlite3.Connection,
    collection_id: int,
    story_id: str,
    spread_id: str | None = None,
) -> tuple[int, bool]:
    """Idempotently save a story or spread. Returns (item_id, created)."""
    with db.transaction(connection):
        if get(connection, collection_id) is None:
            raise CollectionError("Collection not found", 404)
        story = connection.execute(
            "SELECT deleted_at FROM stories WHERE id = ?", (story_id,)
        ).fetchone()
        if story is None or story["deleted_at"] is not None:
            raise CollectionError("Story not found", 404)
        if spread_id is not None:
            spread = connection.execute(
                """
                SELECT 1 FROM spreads
                WHERE story_id = ? AND spread_id = ? AND deleted_at IS NULL
                """,
                (story_id, spread_id),
            ).fetchone()
            if spread is None:
                raise CollectionError("Spread not found", 404)

        if spread_id is None:
            existing = connection.execute(
                """
                SELECT id FROM collection_items
                WHERE collection_id = ? AND story_id = ? AND spread_id IS NULL
                """,
                (collection_id, story_id),
            ).fetchone()
        else:
            existing = connection.execute(
                """
                SELECT id FROM collection_items
                WHERE collection_id = ? AND story_id = ? AND spread_id = ?
                """,
                (collection_id, story_id, spread_id),
            ).fetchone()

        if existing is not None:
            return int(existing["id"]), False

        cursor = connection.execute(
            """
            INSERT INTO collection_items
                (collection_id, story_id, spread_id, sort_order, added_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                collection_id,
                story_id,
                spread_id,
                _next_item_order(connection, collection_id),
                db.utc_now(),
            ),
        )
        return int(cursor.lastrowid or 0), True


def remove_item(
    connection: sqlite3.Connection, collection_id: int, item_id: int
) -> bool:
    with db.transaction(connection):
        cursor = connection.execute(
            "DELETE FROM collection_items WHERE id = ? AND collection_id = ?",
            (item_id, collection_id),
        )
        return cursor.rowcount > 0


def reorder(
    connection: sqlite3.Connection, collection_id: int, item_ids: Sequence[int]
) -> None:
    with db.transaction(connection):
        if get(connection, collection_id) is None:
            raise CollectionError("Collection not found", 404)
        owned = {
            row["id"]
            for row in connection.execute(
                "SELECT id FROM collection_items WHERE collection_id = ?",
                (collection_id,),
            )
        }
        unknown = [item_id for item_id in item_ids if item_id not in owned]
        if unknown:
            raise CollectionError("Some items do not belong to this collection", 422)
        ordered = list(dict.fromkeys(item_ids))
        ordered += [item_id for item_id in sorted(owned) if item_id not in ordered]
        connection.executemany(
            "UPDATE collection_items SET sort_order = ? WHERE id = ? AND collection_id = ?",
            [(index, item_id, collection_id) for index, item_id in enumerate(ordered)],
        )


def transfer(
    connection: sqlite3.Connection,
    source_id: int,
    target_id: int,
    item_ids: Iterable[int],
    *,
    mode: str,
) -> dict[str, int]:
    """Move or copy saved references between collections, skipping duplicates."""
    if mode not in {"move", "copy"}:
        raise CollectionError("mode must be 'move' or 'copy'")
    with db.transaction(connection):
        if get(connection, source_id) is None or get(connection, target_id) is None:
            raise CollectionError("Collection not found", 404)
        if source_id == target_id:
            raise CollectionError("Source and destination are the same collection")

        changed = 0
        skipped = 0
        for item_id in item_ids:
            row = connection.execute(
                "SELECT story_id, spread_id FROM collection_items WHERE id = ? AND collection_id = ?",
                (item_id, source_id),
            ).fetchone()
            if row is None:
                skipped += 1
                continue

            if row["spread_id"] is None:
                duplicate = connection.execute(
                    """
                    SELECT id FROM collection_items
                    WHERE collection_id = ? AND story_id = ? AND spread_id IS NULL
                    """,
                    (target_id, row["story_id"]),
                ).fetchone()
            else:
                duplicate = connection.execute(
                    """
                    SELECT id FROM collection_items
                    WHERE collection_id = ? AND story_id = ? AND spread_id = ?
                    """,
                    (target_id, row["story_id"], row["spread_id"]),
                ).fetchone()

            if duplicate is not None:
                skipped += 1
                if mode == "move":
                    connection.execute(
                        "DELETE FROM collection_items WHERE id = ?", (item_id,)
                    )
                    changed += 1
                continue

            if mode == "move":
                connection.execute(
                    "UPDATE collection_items SET collection_id = ?, sort_order = ? WHERE id = ?",
                    (target_id, _next_item_order(connection, target_id), item_id),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO collection_items
                        (collection_id, story_id, spread_id, sort_order, added_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        target_id,
                        row["story_id"],
                        row["spread_id"],
                        _next_item_order(connection, target_id),
                        db.utc_now(),
                    ),
                )
            changed += 1
        return {"changed": changed, "skipped": skipped}


def saved_items(
    connection: sqlite3.Connection, story_id: str, spread_id: str | None
) -> list[dict]:
    """Saved references to one story or spread, with the item ids needed to remove them."""
    if spread_id is None:
        rows = connection.execute(
            "SELECT id, collection_id FROM collection_items WHERE story_id = ? AND spread_id IS NULL",
            (story_id,),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT id, collection_id FROM collection_items
            WHERE story_id = ? AND spread_id = ?
            """,
            (story_id, spread_id),
        ).fetchall()
    return [
        {"item_id": int(row["id"]), "collection_id": int(row["collection_id"])}
        for row in rows
    ]


def collections_containing(
    connection: sqlite3.Connection, story_id: str, spread_id: str | None
) -> list[int]:
    if spread_id is None:
        rows = connection.execute(
            "SELECT collection_id FROM collection_items WHERE story_id = ? AND spread_id IS NULL",
            (story_id,),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT collection_id FROM collection_items
            WHERE story_id = ? AND spread_id = ?
            """,
            (story_id, spread_id),
        ).fetchall()
    return [int(row["collection_id"]) for row in rows]


def item_counts(connection: sqlite3.Connection) -> dict[int, int]:
    return {
        int(row["collection_id"]): int(row["total"])
        for row in connection.execute(
            "SELECT collection_id, COUNT(*) AS total FROM collection_items GROUP BY collection_id"
        )
    }


def cover_images(connection: sqlite3.Connection) -> dict[int, list[str]]:
    """Up to four available images per collection, in saved order."""
    rows = connection.execute(
        """
        SELECT ci.collection_id, ci.story_id,
               COALESCE(sp.spread_id, fs.spread_id) AS image_spread
        FROM collection_items ci
        JOIN stories s ON s.id = ci.story_id AND s.deleted_at IS NULL
        LEFT JOIN spreads sp
               ON sp.story_id = ci.story_id AND sp.spread_id = ci.spread_id
              AND sp.deleted_at IS NULL
        LEFT JOIN spreads fs
               ON fs.story_id = s.id AND fs.deleted_at IS NULL
              AND fs.position = (
                    SELECT MIN(position) FROM spreads
                    WHERE story_id = s.id AND deleted_at IS NULL
                  )
        ORDER BY ci.collection_id, ci.sort_order, ci.id
        """
    ).fetchall()

    covers: dict[int, list[str]] = {}
    for row in rows:
        if not row["image_spread"]:
            continue
        bucket = covers.setdefault(int(row["collection_id"]), [])
        if len(bucket) < 4:
            bucket.append(f"/files/{row['story_id']}/{row['image_spread']}")
    return covers


def list_with_metadata(connection: sqlite3.Connection) -> list[dict]:
    """Flat collection list with paths, item counts and cover images."""
    rows = all_collections(connection)
    by_id = {int(row["id"]): row for row in rows}
    counts = item_counts(connection)
    covers = cover_images(connection)

    def path_for(collection_id: int) -> list[str]:
        names: list[str] = []
        current: int | None = collection_id
        seen: set[int] = set()
        while current is not None and current not in seen and current in by_id:
            seen.add(current)
            names.append(by_id[current]["name"])
            current = by_id[current]["parent_id"]
        return list(reversed(names))

    return [
        {
            "id": int(row["id"]),
            "name": row["name"],
            "parent_id": row["parent_id"],
            "item_count": counts.get(int(row["id"]), 0),
            "covers": covers.get(int(row["id"]), []),
            "path": path_for(int(row["id"])),
        }
        for row in rows
    ]
