"""SQLite access for the M0 scaffold.

The schema here is deliberately minimal: it exists to prove that a database on
the persistent volume survives a restart and a redeploy. The real library schema
(DEVELOPMENT_PLAN.md section 3.3) replaces these tables in M1.
"""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    version INTEGER NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS persistence_probe (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    token TEXT NOT NULL,
    written_at TEXT NOT NULL,
    app_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS diagnostic_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    storage_name TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    content_type TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    """UTC timestamp in ISO 8601 with a Z suffix."""
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path, timeout=5.0, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextlib.contextmanager
def open_db(database_path: Path) -> Iterator[sqlite3.Connection]:
    connection = connect(database_path)
    try:
        yield connection
    finally:
        connection.close()


@contextlib.contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    else:
        connection.execute("COMMIT")


def initialise(database_path: Path) -> None:
    """Create the schema if needed and refuse a database from another version."""
    with open_db(database_path) as connection:
        connection.executescript(SCHEMA)
        with transaction(connection):
            connection.execute(
                "INSERT OR IGNORE INTO schema_meta (id, version, applied_at) VALUES (1, ?, ?)",
                (SCHEMA_VERSION, utc_now()),
            )
            row = connection.execute(
                "SELECT version FROM schema_meta WHERE id = 1"
            ).fetchone()
            if row is not None and row["version"] != SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {row['version']} does not match the "
                    f"application's version {SCHEMA_VERSION}."
                )


def read_probe(connection: sqlite3.Connection) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT token, written_at, app_version FROM persistence_probe WHERE id = 1"
    ).fetchone()


def write_probe(connection: sqlite3.Connection, token: str, app_version: str) -> sqlite3.Row:
    with transaction(connection):
        connection.execute(
            """
            INSERT INTO persistence_probe (id, token, written_at, app_version)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                token = excluded.token,
                written_at = excluded.written_at,
                app_version = excluded.app_version
            """,
            (token, utc_now(), app_version),
        )
    row = read_probe(connection)
    assert row is not None  # written in the transaction above
    return row


def insert_asset(
    connection: sqlite3.Connection,
    *,
    storage_name: str,
    sha256: str,
    size_bytes: int,
    content_type: str,
) -> int:
    with transaction(connection):
        cursor = connection.execute(
            """
            INSERT INTO diagnostic_assets (storage_name, sha256, size_bytes, content_type, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (storage_name, sha256, size_bytes, content_type, utc_now()),
        )
        return int(cursor.lastrowid or 0)


def list_assets(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    return connection.execute(
        """
        SELECT id, storage_name, sha256, size_bytes, created_at
        FROM diagnostic_assets
        ORDER BY id DESC
        """
    ).fetchall()


def get_asset(connection: sqlite3.Connection, asset_id: int) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT id, storage_name, sha256, size_bytes, content_type
        FROM diagnostic_assets
        WHERE id = ?
        """,
        (asset_id,),
    ).fetchone()


def ping(database_path: Path) -> bool:
    try:
        with open_db(database_path) as connection:
            connection.execute("SELECT 1").fetchone()
    except sqlite3.Error:
        return False
    return True


def file_sizes(database_path: Path) -> dict[str, int]:
    """Sizes of the database file and its WAL companions."""
    sizes: dict[str, int] = {}
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{database_path}{suffix}")
        sizes[candidate.name] = candidate.stat().st_size if candidate.exists() else 0
    return sizes
