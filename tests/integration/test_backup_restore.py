from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import build_settings, csrf_header, seed_library, sign_in
from tools.backup import backup_library, sha256_file
from tools.restore import restore_library


def test_backup_and_restore_round_trip(tmp_path):
    settings = build_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        created = seed_library(client, tmp_path, [{"keywords": {"mood": ["quiet"]}}])
        sign_in(client)
        headers = csrf_header(client)
        collection = client.post(
            "/api/collections", json={"name": "Backed up"}, headers=headers
        ).json()
        client.post(
            f"/api/collections/{collection['id']}/items",
            json={"story_id": created[0]["id"]},
            headers=headers,
        )

    backup_dir = tmp_path / "backup"
    manifest = backup_library(settings.data_dir, backup_dir)
    assert manifest["counts"] == {
        "stories": 1,
        "spreads": 2,
        "collections": 1,
        "collection_items": 1,
    }
    assert len(manifest["files"]) == 2

    restored = tmp_path / "restored"
    result = restore_library(backup_dir, restored, confirm=True)
    assert result["counts"] == manifest["counts"]
    for entry in manifest["files"]:
        path = restored / "media" / entry["storage_key"]
        assert sha256_file(path) == entry["sha256"]

    # The restored directory is a working library.
    restored_settings = build_settings(tmp_path, DATA_DIR=str(restored))
    with TestClient(create_app(restored_settings)) as client:
        sign_in(client)
        page = client.get("/collections")
        assert page.status_code == 200
        assert "Backed up" in page.text
        image = client.get(f"/files/{created[0]['id']}/spread_01")
        assert image.status_code == 200


def test_restore_refuses_unsafe_targets(tmp_path):
    settings = build_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        seed_library(client, tmp_path, [{"keywords": {"mood": ["quiet"]}}])
    backup_dir = tmp_path / "backup"
    backup_library(settings.data_dir, backup_dir)

    with pytest.raises(RuntimeError, match="--confirm"):
        restore_library(backup_dir, tmp_path / "other", confirm=False)

    target = tmp_path / "restored"
    restore_library(backup_dir, target, confirm=True)
    with pytest.raises(RuntimeError, match="not empty"):
        restore_library(backup_dir, target, confirm=True)


def test_backup_refuses_to_write_inside_the_data_directory(tmp_path):
    settings = build_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        seed_library(client, tmp_path, [{"keywords": {"mood": ["quiet"]}}])

    with pytest.raises(RuntimeError, match="outside DATA_DIR"):
        backup_library(settings.data_dir, settings.data_dir / "backups")


def test_restore_detects_a_tampered_image(tmp_path):
    settings = build_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        seed_library(client, tmp_path, [{"keywords": {"mood": ["quiet"]}}])
    backup_dir = tmp_path / "backup"
    manifest = backup_library(settings.data_dir, backup_dir)

    entry = manifest["files"][0]
    tampered = backup_dir / "media" / entry["storage_key"]
    tampered.write_bytes(tampered.read_bytes() + b"tampered")

    with pytest.raises(RuntimeError, match="checksum"):
        restore_library(backup_dir, tmp_path / "restored", confirm=True)
