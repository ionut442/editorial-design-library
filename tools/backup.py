#!/usr/bin/env python
"""Back up the database and every referenced image into one directory.

The SQLite online backup API produces a consistent copy while the app keeps
running; images are copied and verified against the SHA-256 recorded in the
database. The manifest records counts, versions and checksums so a restore can
prove it produced the same library.

    python tools/backup.py --data-dir ./data --output ./backups/2026-11-26
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import APP_VERSION  # noqa: E402

CHUNK_SIZE = 1024 * 1024
DATABASE_NAME = "library.sqlite3"
MANIFEST_NAME = "manifest.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {
        "stories": connection.execute(
            "SELECT COUNT(*) FROM stories WHERE deleted_at IS NULL"
        ).fetchone()[0],
        "spreads": connection.execute(
            "SELECT COUNT(*) FROM spreads WHERE deleted_at IS NULL"
        ).fetchone()[0],
        "collections": connection.execute("SELECT COUNT(*) FROM collections").fetchone()[0],
        "collection_items": connection.execute(
            "SELECT COUNT(*) FROM collection_items"
        ).fetchone()[0],
    }


def backup_library(data_dir: Path, output_dir: Path) -> dict:
    """Copy the live database and all referenced images, verifying checksums."""
    data_dir = Path(data_dir).resolve()
    output_dir = Path(output_dir).resolve()
    database = data_dir / DATABASE_NAME

    if not database.is_file():
        raise RuntimeError(f"No database at {database}")
    if output_dir == data_dir or data_dir in output_dir.parents:
        raise RuntimeError("The backup must be written outside DATA_DIR")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"{output_dir} is not empty; choose a new backup directory")
    output_dir.mkdir(parents=True, exist_ok=True)

    target_database = output_dir / DATABASE_NAME
    source = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    destination = sqlite3.connect(target_database)
    try:
        with destination:
            source.backup(destination)
    finally:
        destination.close()
        source.close()

    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    try:
        schema_version = connection.execute(
            "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
        ).fetchone()[0]
        counts = _counts(connection)
        rows = connection.execute(
            "SELECT storage_key, sha256, size_bytes FROM spreads ORDER BY storage_key"
        ).fetchall()
    finally:
        connection.close()

    files = []
    for row in rows:
        source_path = data_dir / "media" / row["storage_key"]
        if not source_path.is_file():
            raise RuntimeError(f"Referenced image is missing: {source_path}")
        destination_path = output_dir / "media" / row["storage_key"]
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination_path)
        actual = sha256_file(destination_path)
        if actual != row["sha256"]:
            raise RuntimeError(f"Checksum mismatch after copying {source_path}")
        files.append(
            {
                "storage_key": row["storage_key"],
                "sha256": actual,
                "size_bytes": destination_path.stat().st_size,
            }
        )

    manifest = {
        "format": 1,
        "created_at": datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z"),
        "app_version": APP_VERSION,
        "schema_version": int(schema_version),
        "counts": counts,
        "database": {
            "file": DATABASE_NAME,
            "sha256": sha256_file(target_database),
            "size_bytes": target_database.stat().st_size,
        },
        "files": files,
    }
    (output_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Back up the library.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path("backups") / stamp

    try:
        manifest = backup_library(args.data_dir, output)
    except RuntimeError as error:
        print(f"backup failed: {error}", file=sys.stderr)
        return 1

    counts = manifest["counts"]
    print(
        f"backed up {counts['stories']} stories, {counts['spreads']} spreads, "
        f"{len(manifest['files'])} image files to {output.resolve()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
