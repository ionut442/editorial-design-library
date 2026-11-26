from __future__ import annotations

import hashlib
import io
import json
import zipfile

from tests.conftest import csrf_from, csrf_header, seed_library, sign_in

DESIGN = {"colour": ["black and white"], "typography": ["oversized"]}


def test_story_download_contains_every_spread_and_a_manifest(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    story_id = created[0]["id"]
    sign_in(client)

    response = client.get(f"/api/items/{story_id}/download")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
        images = [name for name in names if name.endswith(".avif")]
        assert len(images) == 2
        assert all(story_id in name for name in images)
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["kind"] == "story"
        assert len(manifest["spreads"]) == 2
        assert manifest["spreads"][0]["file"] == images[0]
        digest = hashlib.sha256(archive.read(images[0])).hexdigest()
        assert digest == manifest["spreads"][0]["sha256"]


def test_collection_export_includes_manifest_and_saved_refs(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    sign_in(client)
    headers = csrf_header(client)
    collection = client.post(
        "/api/collections", json={"name": "Export board"}, headers=headers
    ).json()
    client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": created[0]["id"]},
        headers=headers,
    )
    client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": created[0]["id"], "spread_id": "spread_02"},
        headers=headers,
    )

    response = client.get(f"/api/collections/{collection['id']}/export")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["kind"] == "collection"
        assert manifest["collection"]["name"] == "Export board"
        assert len(manifest["items"]) == 2
        assert all(item["missing"] is False for item in manifest["items"])
        images = [name for name in archive.namelist() if name.endswith(".avif")]
        assert len(images) == 2


def test_export_requires_a_session_and_reports_missing_items(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    sign_in(client)
    headers = csrf_header(client)
    collection = client.post(
        "/api/collections", json={"name": "Gone"}, headers=headers
    ).json()
    client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": created[0]["id"], "spread_id": "spread_02"},
        headers=headers,
    )
    client.delete(
        f"/api/stories/{created[0]['id']}",
        headers={"Authorization": "Bearer test-ingest-token-0123456789abcdef"},
    )

    with zipfile.ZipFile(
        io.BytesIO(client.get(f"/api/collections/{collection['id']}/export").content)
    ) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["items"][0]["missing"] is True

    token = csrf_from(client.get("/").text)
    client.post("/logout", data={"csrf_token": token})
    assert client.get(f"/api/items/{created[0]['id']}/download").status_code == 401
