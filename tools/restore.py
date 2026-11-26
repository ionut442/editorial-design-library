#!/usr/bin/env python
"""Restore a backup into an empty data directory and verify every checksum.

Refuses to write into a non-empty directory, so a live library is never
overwritten by accident. After copying, the restored database is opened and its
schema version and row counts are compared with the manifest.

    python tools/restore.py --backup ./backups/2026-11-26 --data-dir ./restore-test --confirm
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.backup import DATABASE_NAME, MANIFEST_NAME, sha256_file  # noqa: E402


def restore_library(backup_dir: Path, data_dir: Path, *, confirm: bool) -> dict:
    """Copy a verified backup into an empty directory."""
    backup_dir = Path(backup_dir).resolve()
    data_dir = Path(data_dir).resolve()
    manifest_path = backup_dir / MANIFEST_NAME

    if not manifest_path.is_file():
        raise RuntimeError(f"No manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not confirm:
        raise RuntimeError("Refusing to restore without --confirm")
    if data_dir.exists() and any(data_dir.iterdir()):
        raise RuntimeError(f"{data_dir} is not empty; restore into a clean directory")

    source_database = backup_dir / manifest["database"]["file"]
    if sha256_file(source_database) != manifest["database"]["sha256"]:
        raise RuntimeError("Backup database checksum does not match the manifest")

    data_dir.mkdir(parents=True, exist_ok=True)
    target_database = data_dir / DATABASE_NAME
    shutil.copy2(source_database, target_database)

    for entry in manifest["files"]:
        source = backup_dir / "media" / entry["storage_key"]
        if not source.is_file():
            raise RuntimeError(f"Backup image is missing: {source}")
        if sha256_file(source) != entry["sha256"]:
            raise RuntimeError(f"Backup image checksum mismatch: {source}")
        destination = data_dir / "media" / entry["storage_key"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    connection = sqlite3.connect(target_database)
    try:
        version = connection.execute(
            "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
        ).fetchone()[0]
        counts = {
            "stories": connection.execute(
                "SELECT COUNT(*) FROM stories WHERE deleted_at IS NULL"
            ).fetchone()[0],
            "spreads": connection.execute(
                "SELECT COUNT(*) FROM spreads WHERE deleted_at IS NULL"
            ).fetchone()[0],
            "collections": connection.execute(
                "SELECT COUNT(*) FROM collections"
            ).fetchone()[0],
            "collection_items": connection.execute(
                "SELECT COUNT(*) FROM collection_items"
            ).fetchone()[0],
        }
    finally:
        connection.close()

    if int(version) != int(manifest["schema_version"]):
        raise RuntimeError(
            f"Restored schema version {version} does not match "
            f"manifest {manifest['schema_version']}"
        )
    if counts != manifest["counts"]:
        raise RuntimeError(f"Restored counts {counts} do not match {manifest['counts']}")

    return {"manifest": manifest, "counts": counts, "schema_version": int(version)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Restore a library backup.")
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Required: confirms writing into the empty target directory",
    )
    args = parser.parse_args(argv)

    try:
        result = restore_library(args.backup, args.data_dir, confirm=args.confirm)
    except (RuntimeError, OSError, KeyError, json.JSONDecodeError) as error:
        print(f"restore failed: {error}", file=sys.stderr)
        return 1

    counts = result["counts"]
    print(
        f"restored {counts['stories']} stories, {counts['spreads']} spreads, "
        f"{counts['collection_items']} saved items into {args.data_dir.resolve()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
