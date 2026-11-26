from __future__ import annotations

import hashlib
import re

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import build_settings, csrf_from, make_avif, sign_in


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_index_requires_sign_in(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_login_rejects_wrong_password(client):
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


def test_sign_in_reaches_the_protected_page(client):
    sign_in(client)
    response = client.get("/")
    assert response.status_code == 200
    assert "Persistence check" in response.text
    assert response.headers["cache-control"] == "private, no-store"


def test_signed_in_owner_skips_the_login_page(client):
    sign_in(client)
    response = client.get("/login", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_logout_requires_csrf_and_ends_the_session(client):
    sign_in(client)
    token = csrf_from(client.get("/").text)
    client.post("/logout", data={"csrf_token": token}, follow_redirects=False)
    assert client.get("/", follow_redirects=False).status_code == 303


def test_probe_token_survives_a_restart(tmp_path):
    settings = build_settings(tmp_path)

    with TestClient(create_app(settings)) as first:
        sign_in(first)
        token = csrf_from(first.get("/").text)
        first.post("/_diag/probe", data={"csrf_token": token}, follow_redirects=False)
        page = first.get("/").text
        written = re.search(r'<code class="token">([0-9a-f]{16})</code>', page)
        assert written, "probe token was not rendered"
        probe_token = written.group(1)

    # A new process would build a new application object over the same data dir.
    with TestClient(create_app(settings)) as second:
        sign_in(second)
        assert probe_token in second.get("/").text


def test_avif_upload_and_authenticated_delivery(client, tmp_path):
    sign_in(client)
    token = csrf_from(client.get("/").text)
    source = make_avif(tmp_path / "spread.avif")
    expected = hashlib.sha256(source.read_bytes()).hexdigest()

    with source.open("rb") as handle:
        response = client.post(
            "/_diag/upload",
            data={"csrf_token": token},
            files={"image": ("spread.avif", handle, "image/avif")},
            follow_redirects=False,
        )
    assert response.status_code == 303, response.text

    page = client.get("/").text
    assert expected in page, "stored checksum is not shown on the page"
    asset_id = re.search(r'src="/_diag/files/(\d+)"', page)
    assert asset_id, "uploaded asset was not linked"

    download = client.get(f"/_diag/files/{asset_id.group(1)}")
    assert download.status_code == 200
    assert download.headers["content-type"] == "image/avif"
    assert download.headers["cache-control"] == "private, no-store"
    assert hashlib.sha256(download.content).hexdigest() == expected


def test_asset_delivery_requires_a_session(client, tmp_path):
    sign_in(client)
    token = csrf_from(client.get("/").text)
    source = make_avif(tmp_path / "private.avif")
    with source.open("rb") as handle:
        client.post(
            "/_diag/upload",
            data={"csrf_token": token},
            files={"image": ("private.avif", handle, "image/avif")},
            follow_redirects=False,
        )
    asset_id = re.search(r'src="/_diag/files/(\d+)"', client.get("/").text).group(1)

    client.post("/logout", data={"csrf_token": csrf_from(client.get("/login").text)}, follow_redirects=False)
    assert client.get(f"/_diag/files/{asset_id}").status_code == 401


def test_upload_rejects_a_non_avif_file(client):
    sign_in(client)
    token = csrf_from(client.get("/").text)
    response = client.post(
        "/_diag/upload",
        data={"csrf_token": token},
        files={"image": ("fake.avif", b"\x89PNG\r\n\x1a\n" + b"0" * 200, "image/avif")},
        follow_redirects=False,
    )
    assert response.status_code == 422


def test_upload_rejects_a_file_over_the_limit(tmp_path):
    settings = build_settings(tmp_path, MAX_UPLOAD_BYTES="2048")
    with TestClient(create_app(settings)) as client:
        sign_in(client)
        token = csrf_from(client.get("/").text)
        oversized = b"\x00\x00\x00\x20ftypavif" + b"0" * 4096
        response = client.post(
            "/_diag/upload",
            data={"csrf_token": token},
            files={"image": ("big.avif", oversized, "image/avif")},
            follow_redirects=False,
        )
        assert response.status_code == 413


def test_upload_requires_csrf(client, tmp_path):
    sign_in(client)
    source = make_avif(tmp_path / "spread.avif")
    with source.open("rb") as handle:
        response = client.post(
            "/_diag/upload",
            files={"image": ("spread.avif", handle, "image/avif")},
            follow_redirects=False,
        )
    assert response.status_code == 403


def test_diagnostics_can_be_switched_off(tmp_path):
    settings = build_settings(tmp_path, ENABLE_DIAGNOSTICS="0")
    with TestClient(create_app(settings)) as client:
        sign_in(client)
        token = csrf_from(client.get("/").text)
        assert (
            client.post(
                "/_diag/probe", data={"csrf_token": token}, follow_redirects=False
            ).status_code
            == 404
        )
        assert client.get("/_diag/files/1").status_code == 404


def test_failed_upload_leaves_no_record_or_file(client, tmp_path):
    sign_in(client)
    token = csrf_from(client.get("/").text)
    client.post(
        "/_diag/upload",
        data={"csrf_token": token},
        files={"image": ("fake.avif", b"not an image at all", "image/avif")},
        follow_redirects=False,
    )
    page = client.get("/").text
    assert 'src="/_diag/files/' not in page


@pytest.mark.parametrize(
    "header",
    [
        b"\x00\x00\x00\x20ftypavis",
        b"\x00\x00\x00\x20ftypmif1avif",
    ],
)
def test_avif_header_detection_accepts_real_brands(header):
    from app.diagnostics import looks_like_avif

    assert looks_like_avif(header + b"\x00" * 16)


def test_avif_header_detection_rejects_other_formats():
    from app.diagnostics import looks_like_avif

    assert not looks_like_avif(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    assert not looks_like_avif(b"")
