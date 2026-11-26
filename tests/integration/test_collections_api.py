from __future__ import annotations

from tests.conftest import csrf_from, csrf_header, push, seed_library, sign_in

DESIGN = {"colour": ["black and white"], "typography": ["oversized"]}
WARM = {"colour": ["warm"], "imagery": ["collage"]}


def create_collection(client, name, parent_id=None):
    response = client.post(
        "/api/collections",
        json={"name": name, "parent_id": parent_id},
        headers=csrf_header(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_collection_writes_require_csrf(client):
    sign_in(client)
    token = csrf_from(client.get("/").text)
    assert client.post("/api/collections", json={"name": "Board"}).status_code == 403
    assert (
        client.post(
            "/api/collections",
            json={"name": "Board"},
            headers={"X-CSRF-Token": token},
        ).status_code
        == 201
    )


def test_nested_collections_and_duplicate_names(client):
    sign_in(client)
    root = create_collection(client, "Moodboards")
    child = create_collection(client, "Monochrome", root["id"])

    duplicate_child = client.post(
        "/api/collections",
        json={"name": "monochrome", "parent_id": root["id"]},
        headers=csrf_header(client),
    )
    assert duplicate_child.status_code == 409

    duplicate_root = client.post(
        "/api/collections",
        json={"name": "Moodboards"},
        headers=csrf_header(client),
    )
    assert duplicate_root.status_code == 409

    page = client.get(f"/collections/{child['id']}")
    assert page.status_code == 200
    assert "Moodboards" in page.text
    assert "Monochrome" in page.text


def test_save_story_and_spread_idempotently(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    story_id = created[0]["id"]
    sign_in(client)
    collection = create_collection(client, "Saved")

    first = client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": story_id},
        headers=csrf_header(client),
    )
    assert first.status_code == 201
    assert first.json()["created"] is True

    again = client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": story_id},
        headers=csrf_header(client),
    )
    assert again.status_code == 200
    assert again.json()["created"] is False
    assert again.json()["item_id"] == first.json()["item_id"]

    spread = client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": story_id, "spread_id": "spread_02"},
        headers=csrf_header(client),
    )
    assert spread.status_code == 201

    detail = client.get(f"/api/collections/{collection['id']}").json()
    assert len(detail["items"]) == 2
    assert detail["items"][0]["image_url"].endswith("/spread_01")
    assert detail["items"][1]["image_url"].endswith("/spread_02")
    assert detail["items"][0]["spread_id"] is None
    assert detail["items"][1]["spread_id"] == "spread_02"

    saved = client.get(f"/api/saved?story_id={story_id}&spread_id=spread_02").json()
    assert saved["collection_ids"] == [collection["id"]]


def test_reorder_and_transfer_between_collections(client, tmp_path):
    created = seed_library(
        client, tmp_path, [{"keywords": DESIGN}, {"keywords": WARM}]
    )
    sign_in(client)
    source = create_collection(client, "Source")
    target = create_collection(client, "Target")
    headers = csrf_header(client)

    item_ids = []
    for story in created:
        response = client.post(
            f"/api/collections/{source['id']}/items",
            json={"story_id": story["id"]},
            headers=headers,
        )
        item_ids.append(response.json()["item_id"])

    reorder = client.post(
        f"/api/collections/{source['id']}/items/reorder",
        json={"item_ids": list(reversed(item_ids))},
        headers=headers,
    )
    assert reorder.status_code == 200
    detail = client.get(f"/api/collections/{source['id']}").json()
    assert [item["item_id"] for item in detail["items"]] == list(reversed(item_ids))

    transfer = client.post(
        f"/api/collections/{source['id']}/items/transfer",
        json={"target_id": target["id"], "item_ids": [item_ids[0]], "mode": "move"},
        headers=headers,
    )
    assert transfer.status_code == 200
    assert transfer.json()["changed"] == 1
    assert len(client.get(f"/api/collections/{source['id']}").json()["items"]) == 1
    assert len(client.get(f"/api/collections/{target['id']}").json()["items"]) == 1

    copy = client.post(
        f"/api/collections/{target['id']}/items/transfer",
        json={"target_id": source["id"], "item_ids": [item_ids[0]], "mode": "copy"},
        headers=headers,
    )
    assert copy.status_code == 200
    assert len(client.get(f"/api/collections/{source['id']}").json()["items"]) == 2


def test_delete_requires_confirmation_and_keeps_sources(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    sign_in(client)
    root = create_collection(client, "Root")
    child = create_collection(client, "Child", root["id"])
    headers = csrf_header(client)
    client.post(
        f"/api/collections/{child['id']}/items",
        json={"story_id": created[0]["id"]},
        headers=headers,
    )

    refused = client.delete(f"/api/collections/{root['id']}", headers=headers)
    assert refused.status_code == 409
    assert refused.json()["collections"] == 2

    deleted = client.delete(
        f"/api/collections/{root['id']}?confirm=subtree", headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["collections"] == 2
    assert deleted.json()["items"] == 1

    assert client.get(f"/collections/{root['id']}").status_code == 404
    assert client.get(f"/item/{created[0]['id']}").status_code == 200
    assert len(client.get("/api/items").json()["items"]) == 1


def test_removed_source_spread_shows_as_missing(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    sign_in(client)
    collection = create_collection(client, "Saved spread")
    headers = csrf_header(client)
    client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": created[0]["id"], "spread_id": "spread_02"},
        headers=headers,
    )

    client.delete(f"/api/stories/{created[0]['id']}", headers={"Authorization": "Bearer test-ingest-token-0123456789abcdef"})

    detail = client.get(f"/api/collections/{collection['id']}").json()
    assert detail["items"][0]["missing"] is True
    assert detail["items"][0]["image_url"] is None

    page = client.get(f"/collections/{collection['id']}")
    assert "No longer available" in page.text

    item_id = detail["items"][0]["item_id"]
    removed = client.delete(
        f"/api/collections/{collection['id']}/items/{item_id}", headers=headers
    )
    assert removed.status_code == 200


def test_collection_search_uses_the_shared_ranking(client, tmp_path):
    created = seed_library(
        client,
        tmp_path,
        [
            {"title": "Monochrome Feature", "keywords": DESIGN},
            {"title": "Warm Collage", "keywords": WARM},
        ],
    )
    sign_in(client)
    collection = create_collection(client, "Search board")
    headers = csrf_header(client)
    for story in created:
        client.post(
            f"/api/collections/{collection['id']}/items",
            json={"story_id": story["id"]},
            headers=headers,
        )

    page = client.get(f"/collections/{collection['id']}?q=black+and+white")
    assert page.status_code == 200
    assert page.text.index("Monochrome Feature") < page.text.index("Warm Collage")
    assert "matching" in page.text


def test_collection_page_lists_covers_and_counts(client, tmp_path):
    created = seed_library(client, tmp_path, [{"keywords": DESIGN}])
    sign_in(client)
    collection = create_collection(client, "Cover board")
    client.post(
        f"/api/collections/{collection['id']}/items",
        json={"story_id": created[0]["id"]},
        headers=csrf_header(client),
    )

    page = client.get("/collections")
    assert page.status_code == 200
    assert "Cover board" in page.text
    assert "1 item" in page.text

    listing = client.get("/api/collections").json()["collections"]
    assert listing[0]["item_count"] == 1
    assert listing[0]["covers"] == [
        f"/files/{created[0]['id']}/spread_01"
    ]


def test_unknown_collection_and_item_are_404(client):
    sign_in(client)
    assert client.get("/collections/999").status_code == 404
    assert (
        client.delete("/api/collections/999/items/1", headers=csrf_header(client)).status_code
        == 404
    )
