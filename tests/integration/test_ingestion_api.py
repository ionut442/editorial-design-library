from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from tests.conftest import (
    AUTH_HEADERS,
    TEST_TOKEN,
    build_settings,
    make_avif,
    make_story,
    push,
    sign_in,
)


def _count(connection, table: str) -> int:
    return connection.execute(f"SELECT COUNT(*) AS total FROM {table}").fetchone()["total"]


def test_push_creates_a_story(client, tmp_path):
    metadata, files = make_story(tmp_path)

    response = push(client, metadata, files)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "added"
    assert body["revision"] == 1
    assert body["spreads"] == 2
    assert len(body["content_hash"]) == 64

    listing = client.get("/api/stories", headers=AUTH_HEADERS)
    assert listing.status_code == 200
    rows = listing.json()["stories"]
    assert [row["id"] for row in rows] == [metadata["id"]]
    assert rows[0]["content_hash"] == body["content_hash"]
    assert rows[0]["deleted"] is False


def test_identical_push_is_unchanged_and_adds_no_rows(client, tmp_path):
    metadata, files = make_story(tmp_path)
    assert push(client, metadata, files).status_code == 201

    with db.open_db(client.app.state.settings.database_path) as connection:
        before = (_count(connection, "stories"), _count(connection, "spreads"))

    response = push(client, metadata, files)
    assert response.status_code == 200
    assert response.json()["status"] == "unchanged"
    assert response.json()["revision"] == 1

    with db.open_db(client.app.state.settings.database_path) as connection:
        after = (_count(connection, "stories"), _count(connection, "spreads"))
    assert after == before


def test_metadata_update_keeps_identity_and_increments_revision(client, tmp_path):
    metadata, files = make_story(tmp_path)
    assert push(client, metadata, files).status_code == 201

    metadata["title"] = "A Better Title"
    metadata["keywords"] = {"mood": ["quiet"]}
    response = push(client, metadata, files)
    assert response.status_code == 200
    assert response.json()["status"] == "updated"
    assert response.json()["revision"] == 2
    assert response.json()["id"] == metadata["id"]

    sign_in(client)
    page = client.get(f"/item/{metadata['id']}").text
    assert "A Better Title" in page
    assert "quiet" in page
    assert "dramatic" not in page

    with db.open_db(client.app.state.settings.database_path) as connection:
        assert _count(connection, "spreads") == 2
        assert _count(connection, "stories") == 1


def test_changed_image_updates_the_same_story(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=2)
    assert push(client, metadata, files).status_code == 201

    replacement = make_avif(
        tmp_path / "replacement.avif", size=(640, 420), colour=(200, 10, 10)
    )
    files[0] = ("spread_01.avif", replacement.read_bytes(), "image/avif")

    response = push(client, metadata, files)
    assert response.status_code == 200
    assert response.json()["status"] == "updated"
    assert response.json()["revision"] == 2

    sign_in(client)
    delivered = client.get(f"/files/{metadata['id']}/spread_01")
    assert hashlib.sha256(delivered.content).hexdigest() == hashlib.sha256(
        replacement.read_bytes()
    ).hexdigest()


def test_invalid_identifier_is_rejected(client, tmp_path):
    metadata, files = make_story(tmp_path)
    metadata["id"] = "../../escape"

    response = push(client, metadata, files)
    assert response.status_code == 422
    assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_missing_spread_file_is_rejected(client, tmp_path):
    metadata, files = make_story(tmp_path)
    response = push(client, metadata, files[:1])
    assert response.status_code == 422
    assert "Missing spread files" in response.json()["error"]
    assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_undeclared_file_is_rejected(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    stray = make_avif(tmp_path / "stray.avif")
    files.append(("stray.avif", stray.read_bytes(), "image/avif"))

    response = push(client, metadata, files)
    assert response.status_code == 422
    assert "Undeclared files" in response.json()["error"]
    assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_non_avif_file_is_rejected(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    files[0] = ("spread_01.avif", b"\x89PNG\r\n\x1a\n" + b"0" * 200, "image/avif")

    response = push(client, metadata, files)
    assert response.status_code == 422
    assert "AVIF" in response.json()["error"]
    assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_unsafe_file_name_is_rejected(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    metadata["spreads"][0]["file"] = "../spread_01.avif"

    response = push(client, metadata, files)
    assert response.status_code == 422
    assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_requests_without_a_valid_token_are_rejected(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)

    assert push(client, metadata, files, token="wrong-token-0123456789").status_code == 401
    assert client.get("/api/stories").status_code == 401
    assert client.get("/api/stories?token=" + TEST_TOKEN).status_code == 401
    assert client.delete(f"/api/stories/{metadata['id']}").status_code == 401
    assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_oversized_image_is_rejected(tmp_path):
    settings = build_settings(tmp_path, MAX_UPLOAD_BYTES="64")
    with TestClient(create_app(settings)) as client:
        metadata, files = make_story(tmp_path, spread_count=1)
        response = push(client, metadata, files)
        assert response.status_code == 413
        assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_story_byte_limit_is_enforced(tmp_path):
    settings = build_settings(tmp_path, MAX_STORY_BYTES="200")
    with TestClient(create_app(settings)) as client:
        metadata, files = make_story(tmp_path, spread_count=2)
        response = push(client, metadata, files)
        assert response.status_code == 413
        assert client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"] == []


def test_delete_tombstones_the_story_and_its_images(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=2)
    assert push(client, metadata, files).status_code == 201
    sign_in(client)

    response = client.delete(f"/api/stories/{metadata['id']}", headers=AUTH_HEADERS)
    assert response.status_code == 200
    assert response.json() == {"status": "deleted", "id": metadata["id"], "spreads": 2}

    rows = client.get("/api/stories", headers=AUTH_HEADERS).json()["stories"]
    assert rows[0]["deleted"] is True

    assert client.get(f"/item/{metadata['id']}").status_code == 404
    assert client.get(f"/files/{metadata['id']}/spread_01").status_code == 404
    assert client.get("/").text.count('class="card-link"') == 0

    again = client.delete(f"/api/stories/{metadata['id']}", headers=AUTH_HEADERS)
    assert again.status_code == 200
    assert again.json()["status"] == "already_deleted"

    assert client.delete("/api/stories/unknown", headers=AUTH_HEADERS).status_code == 404


def test_deleted_story_can_be_uploaded_again(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    assert push(client, metadata, files).status_code == 201
    client.delete(f"/api/stories/{metadata['id']}", headers=AUTH_HEADERS)

    restored = push(client, metadata, files)
    assert restored.status_code == 200
    assert restored.json()["status"] == "updated"
    assert restored.json()["revision"] == 3

    sign_in(client)
    assert client.get(f"/item/{metadata['id']}").status_code == 200


def test_stories_and_images_survive_a_restart(tmp_path):
    settings = build_settings(tmp_path)
    metadata, files = make_story(tmp_path, spread_count=2)

    with TestClient(create_app(settings)) as first:
        sign_in(first)
        assert push(first, metadata, files).status_code == 201
        before = first.get(f"/files/{metadata['id']}/spread_01").content

    with TestClient(create_app(settings)) as second:
        sign_in(second)
        assert second.get(f"/item/{metadata['id']}").status_code == 200
        after = second.get(f"/files/{metadata['id']}/spread_01").content

    assert hashlib.sha256(before).hexdigest() == hashlib.sha256(after).hexdigest()
    assert hashlib.sha256(after).hexdigest() == hashlib.sha256(files[0][1]).hexdigest()


def test_oversized_request_body_is_refused_before_parsing(tmp_path):
    settings = build_settings(tmp_path, MAX_STORY_BYTES="1024")
    with TestClient(create_app(settings)) as client:
        # The guard allows one megabyte of multipart overhead above the limit.
        response = client.post(
            "/api/stories",
            content=b"0" * (1024 * 1024 + 8192),
            headers={
                **AUTH_HEADERS,
                "Content-Type": "multipart/form-data; boundary=x",
            },
        )
        assert response.status_code == 413
