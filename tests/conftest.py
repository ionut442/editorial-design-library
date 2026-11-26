"""Shared test configuration and fixtures.

The environment is populated before `app.main` is imported, because that module
builds a default application object at import time.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("APP_PASSWORD", "gate-test-password")
os.environ.setdefault("SESSION_SECRET", "test-session-secret-not-for-production")
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault(
    "DATA_DIR", str(Path(tempfile.mkdtemp(prefix="edl-default-")) / "data")
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import load_settings  # noqa: E402
from app.main import create_app  # noqa: E402

TEST_PASSWORD = "correct horse battery"


def build_settings(tmp_path: Path, **overrides: str):
    """Settings for a test, backed by a directory unique to that test."""
    env = {
        "APP_PASSWORD": TEST_PASSWORD,
        "SESSION_SECRET": "test-session-secret-not-for-production",
        "APP_ENV": "development",
        "DATA_DIR": str(Path(tmp_path) / "data"),
    }
    env.update(overrides)
    return load_settings(env)


@pytest.fixture()
def settings(tmp_path):
    return build_settings(tmp_path)


@pytest.fixture()
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def csrf_from(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, "page did not contain a CSRF token"
    return match.group(1)


def sign_in(client: TestClient, password: str = TEST_PASSWORD) -> None:
    token = csrf_from(client.get("/login").text)
    response = client.post(
        "/login",
        data={"password": password, "csrf_token": token},
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text


def make_avif(path: Path, size: tuple[int, int] = (400, 260)) -> Path:
    """Write a real, decodable AVIF so delivery is tested with actual bytes."""
    Image = pytest.importorskip("PIL.Image")
    Image.new("RGB", size, (28, 28, 32)).save(path, format="AVIF", quality=60)
    return path
