"""SQLite access, connections and forward-only migrations.

The schema lives in `migrations/*.sql`. A database records every applied
migration in `schema_migrations`; a database written by a newer application
version is refused rather than silently used with a mismatched schema.
"""

from __future__ import annotations

import contextlib
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from app.config import REPO_ROOT

logger = logging.getLogger("edl.db")

SCHEMA_VERSION = 1
MIGRATIONS_DIR = REPO_ROOT / "migrations"

# Tables created by the M0 scaffold. They held throwaway test data only, so a
# legacy database is migrated by dropping them and starting at migration 001.
LEGACY_SCAFFOLD_TABLES = ("persistence_probe", "diagnostic_assets", "schema_meta")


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


def _table_names(connection: sqlite3.Connection) -> set[str]:
    return {
        row["name"]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }


def _drop_legacy_scaffold(connection: sqlite3.Connection, tables: set[str]) -> None:
    """Remove the M0 scaffold's throwaway tables before the library schema."""
    legacy = {"persistence_probe", "diagnostic_assets"} & tables
    old_meta = "schema_meta" in tables and "stories" not in tables
    if not legacy and not old_meta:
        return
    for name in LEGACY_SCAFFOLD_TABLES:
        connection.execute(f"DROP TABLE IF EXISTS {name}")
    logger.warning(
        "Dropped the M0 scaffold tables (%s); they held test data only. "
        "The library schema is applied from migration 001.",
        ", ".join(sorted(legacy)) or "schema_meta",
    )


def _apply_migrations(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )
    applied = {
        row["version"]
        for row in connection.execute("SELECT version FROM schema_migrations")
    }

    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        try:
            version = int(path.name.split("_", 1)[0])
        except ValueError as exc:
            raise RuntimeError(f"Migration file {path.name} has no version prefix") from exc
        if version in applied:
            continue
        connection.executescript(path.read_text(encoding="utf-8"))
        with transaction(connection):
            connection.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (version, path.name, utc_now()),
            )
        logger.info("Applied migration %s", path.name)

    newest = connection.execute(
        "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
    ).fetchone()["version"]
    if newest > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema version {newest} is newer than this application's "
            f"version {SCHEMA_VERSION}. Deploy the matching application version."
        )


def initialise(database_path: Path) -> None:
    """Apply pending migrations to the database, creating it when absent."""
    with open_db(database_path) as connection:
        tables = _table_names(connection)
        _drop_legacy_scaffold(connection, tables)
        _apply_migrations(connection)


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
