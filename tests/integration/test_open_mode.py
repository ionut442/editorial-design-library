from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from tests.conftest import build_settings, csrf_from, make_story, push


@pytest.fixture()
def open_client(tmp_path):
    """Settings with sign-in disabled and no ingestion token."""
    settings = build_settings(tmp_path, AUTH_ENABLED="0", INGEST_TOKEN=None)
    assert settings.auth_enabled is False
    with TestClient(create_app(settings)) as client:
        yield client


def test_gallery_is_open_without_sign_in(open_client):
    response = open_client.get("/", follow_redirects=False)
    assert response.status_code == 200
    assert "The library is empty" in response.text
    assert "Sign out" not in response.text
    assert "sign-in disabled" in response.text


def test_login_page_redirects_to_gallery(open_client):
    response = open_client.get("/login", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_pages_images_and_api_need_no_session(open_client, tmp_path):
    metadata, files = make_story(tmp_path)
    assert push(open_client, metadata, files, token="").status_code == 201

    assert open_client.get("/").status_code == 200
    assert open_client.get(f"/item/{metadata['id']}").status_code == 200
    assert open_client.get("/api/collections").status_code == 200

    image = open_client.get(f"/files/{metadata['id']}/spread_01")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/avif"


def test_mutations_still_require_the_csrf_token(open_client):
    rejected = open_client.post("/api/collections", json={"name": "Mood"})
    assert rejected.status_code == 403

    token = csrf_from(open_client.get("/").text)
    created = open_client.post(
        "/api/collections", json={"name": "Mood"}, headers={"X-CSRF-Token": token}
    )
    assert created.status_code == 201


def test_jpeg_spreads_are_accepted_and_served(open_client, tmp_path):
    folder = tmp_path / "jpeg-story"
    folder.mkdir()
    path = folder / "spread_01.jpg"
    Image.new("RGB", (1200, 800), (30, 40, 50)).save(path, format="JPEG", quality=70)

    payload = {
        "schema_version": 1,
        "id": "british-gq_2021-09_story_01",
        "magazine": "British GQ",
        "issue": "September 2021",
        "title": "It's Hilfiger... but not as we know it",
        "spreads": [
            {"id": "spread_01", "order": 1, "file": "spread_01.jpg", "pages": [52, 53]}
        ],
        "keywords": {"colour": ["yellow"], "source": ["british gq"]},
    }
    response = open_client.post(
        "/api/stories",
        data={"metadata": json.dumps(payload)},
        files=[("files", ("spread_01.jpg", path.read_bytes(), "image/jpeg"))],
    )
    assert response.status_code == 201, response.text

    image = open_client.get("/files/british-gq_2021-09_story_01/spread_01")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert image.content == path.read_bytes()


def test_other_formats_are_still_rejected(open_client):
    payload = {
        "schema_version": 1,
        "id": "demo-2026-01_story_001",
        "magazine": "Demo",
        "issue": "2026-01",
        "title": "GIF is not a spread",
        "spreads": [{"id": "spread_01", "order": 1, "file": "spread_01.gif"}],
    }
    response = open_client.post(
        "/api/stories",
        data={"metadata": json.dumps(payload)},
        files=[("files", ("spread_01.gif", b"GIF89a" + b"\x00" * 64, "image/gif"))],
    )
    assert response.status_code == 422
    assert "AVIF or JPEG" in response.json()["error"]
