from __future__ import annotations

import hashlib
import re

from tests.conftest import AUTH_HEADERS, make_story, push, sign_in


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_index_requires_sign_in(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_login_rejects_wrong_password(client):
    from tests.conftest import csrf_from

    token = csrf_from(client.get("/login").text)
    response = client.post(
        "/login",
        data={"password": "wrong", "csrf_token": token},
        follow_redirects=False,
    )
    assert response.status_code == 401


def test_login_without_csrf_token_is_rejected(client):
    response = client.post(
        "/login", data={"password": "correct horse battery"}, follow_redirects=False
    )
    assert response.status_code == 403


def test_empty_library_has_a_clear_state(client):
    sign_in(client)
    response = client.get("/")
    assert response.status_code == 200
    assert "The library is empty" in response.text
    assert response.headers["cache-control"] == "private, no-store"


def test_signed_in_owner_skips_the_login_page(client):
    sign_in(client)
    response = client.get("/login", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_logout_requires_csrf_and_ends_the_session(client):
    from tests.conftest import csrf_from

    sign_in(client)
    token = csrf_from(client.get("/").text)
    client.post("/logout", data={"csrf_token": token}, follow_redirects=False)
    assert client.get("/", follow_redirects=False).status_code == 303


def test_gallery_shows_only_the_first_spread(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=3)
    assert push(client, metadata, files).status_code == 201
    sign_in(client)

    page = client.get("/").text
    assert page.count('class="card"') == 1
    assert f"/files/{metadata['id']}/spread_01" in page
    assert "/spread_02" not in page
    assert "3 spreads" in page
    # No magazine or issue caption inside a gallery card.
    cards = re.findall(r'<article class="card".*?</article>', page, re.S)
    assert len(cards) == 1
    caption = re.sub(r"<[^>]+>", " ", cards[0])
    assert "WIRED UK" not in caption
    assert "2021-03" not in caption


def test_story_page_lists_every_spread_in_order(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=3)
    assert push(client, metadata, files).status_code == 201
    sign_in(client)

    response = client.get(f"/item/{metadata['id']}")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"

    urls = re.findall(r'(?<!data-)\ssrc="(/files/[^"]+)"', response.text)
    assert urls == [
        f"/files/{metadata['id']}/spread_01",
        f"/files/{metadata['id']}/spread_02",
        f"/files/{metadata['id']}/spread_03",
    ]
    assert "WIRED UK" in response.text
    assert "2021-03" in response.text
    assert "black and white" in response.text


def test_story_page_is_404_for_an_unknown_story(client):
    sign_in(client)
    assert client.get("/item/does-not-exist").status_code == 404


def test_image_delivery_requires_a_session(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    assert push(client, metadata, files).status_code == 201

    response = client.get(f"/files/{metadata['id']}/spread_01")
    assert response.status_code == 401


def test_image_delivery_returns_the_exact_stored_bytes(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    assert push(client, metadata, files).status_code == 201
    expected = hashlib.sha256(files[0][1]).hexdigest()
    sign_in(client)

    response = client.get(f"/files/{metadata['id']}/spread_01")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/avif"
    assert response.headers["cache-control"] == "private, no-store"
    assert hashlib.sha256(response.content).hexdigest() == expected


def test_image_delivery_is_404_for_an_unknown_spread(client, tmp_path):
    metadata, files = make_story(tmp_path, spread_count=1)
    assert push(client, metadata, files).status_code == 201
    sign_in(client)
    assert client.get(f"/files/{metadata['id']}/nope").status_code == 404
    assert client.get("/files/nope/nope").status_code == 404


def test_bearer_token_does_not_open_pages(client):
    response = client.get("/", headers=AUTH_HEADERS, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
