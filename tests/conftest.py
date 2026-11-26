"""Shared test configuration and fixtures.

The environment is populated before `app.main` is imported, because that module
builds a default application object at import time.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEST_PASSWORD = "correct horse battery"
TEST_TOKEN = "test-ingest-token-0123456789abcdef"
AUTH_HEADERS = {"Authorization": f"Bearer {TEST_TOKEN}"}

os.environ.setdefault("APP_PASSWORD", TEST_PASSWORD)
os.environ.setdefault("SESSION_SECRET", "test-session-secret-not-for-production")
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("INGEST_TOKEN", TEST_TOKEN)
os.environ.setdefault(
    "DATA_DIR", str(Path(tempfile.mkdtemp(prefix="edl-default-")) / "data")
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import load_settings  # noqa: E402
from app.main import create_app  # noqa: E402

KEYWORDS = {
    "format": ["feature"],
    "subject": ["technology"],
    "imagery": ["portrait", "photography"],
    "colour": ["black and white"],
    "typography": ["oversized", "serif"],
    "layout": ["asymmetric"],
    "composition": ["negative space"],
    "elements": ["pull quotes"],
    "mood": ["dramatic"],
}


def base_env(tmp_path, **overrides: str) -> dict[str, str]:
    """A complete local environment; overrides replace individual values."""
    env = {
        "AUTH_ENABLED": "1",
        "APP_PASSWORD": TEST_PASSWORD,
        "SESSION_SECRET": "test-session-secret-not-for-production",
        "APP_ENV": "development",
        "INGEST_TOKEN": TEST_TOKEN,
        "DATA_DIR": str(Path(tmp_path) / "data"),
    }
    env.update(overrides)
    return env


def build_settings(tmp_path: Path, **overrides: str):
    """Settings for a test, backed by a directory unique to that test."""
    return load_settings(base_env(tmp_path, **overrides))


@pytest.fixture()
def settings(tmp_path):
    return build_settings(tmp_path)


@pytest.fixture()
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def csrf_from(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html) or re.search(
        r'name="csrf-token" content="([^"]+)"', html
    )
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


def make_avif(
    path: Path,
    size: tuple[int, int] = (400, 260),
    *,
    quality: int = 60,
    colour: tuple[int, int, int] = (28, 28, 32),
) -> Path:
    """Write a real, decodable AVIF so delivery is tested with actual bytes."""
    Image = pytest.importorskip("PIL.Image")
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, colour).save(path, format="AVIF", quality=quality)
    return path


def make_story(
    tmp_path: Path,
    *,
    story_id: str = "wired-uk_2021-03_story_001",
    spread_count: int = 2,
    title: str = "The Quiet Machine",
    keywords: dict[str, list[str]] | None = None,
    size: tuple[int, int] = (600, 400),
    overrides: dict | None = None,
) -> tuple[dict, list[tuple[str, bytes, str]]]:
    """Build a canonical story folder and the multipart payload for it."""
    folder = Path(tmp_path) / story_id
    folder.mkdir(parents=True, exist_ok=True)

    spreads = []
    files: list[tuple[str, bytes, str]] = []
    for index in range(1, spread_count + 1):
        name = f"spread_{index:02d}.avif"
        path = make_avif(
            folder / name, size=size, colour=(20 + index * 20, 30, 40)
        )
        spreads.append(
            {
                "id": f"spread_{index:02d}",
                "file": name,
                "order": index,
                "pages": [10 + 2 * index, 11 + 2 * index],
            }
        )
        files.append((name, path.read_bytes(), "image/avif"))

    metadata = {
        "schema_version": 1,
        "id": story_id,
        "magazine": "WIRED UK",
        "issue": "2021-03",
        "title": title,
        "summary": "A short description of the story.",
        "spreads": spreads,
        "keywords": dict(KEYWORDS if keywords is None else keywords),
    }
    if overrides:
        metadata.update(overrides)
    return metadata, files


def push(
    client: TestClient,
    metadata: dict,
    files: list[tuple[str, bytes, str]],
    *,
    token: str = TEST_TOKEN,
):
    """POST one story to the ingestion API."""
    return client.post(
        "/api/stories",
        data={"metadata": json.dumps(metadata)},
        files=[("files", item) for item in files],
        headers={"Authorization": f"Bearer {token}"},
    )


def seed_library(client: TestClient, tmp_path: Path, entries: list[dict]) -> list[dict]:
    """Ingest several stories; each entry is forwarded to `make_story`."""
    created = []
    for index, entry in enumerate(entries):
        options = {"story_id": f"demo-2026-01_story_{index + 1:03d}"}
        options.update(entry)
        metadata, files = make_story(tmp_path, **options)
        response = push(client, metadata, files)
        assert response.status_code == 201, response.text
        created.append(metadata)
    return created


def csrf_header(client: TestClient) -> dict[str, str]:
    """Sign-in must already have happened; reads the token from the shell."""
    return {"X-CSRF-Token": csrf_from(client.get("/").text)}
