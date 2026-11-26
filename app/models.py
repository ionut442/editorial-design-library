"""Value objects shared by ingestion, storage and repositories."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StoredImage:
    """An image already committed to content-addressed storage."""

    sha256: str
    storage_key: str
    width: int
    height: int
    size_bytes: int


@dataclass(frozen=True)
class SpreadSpec:
    spread_id: str
    position: int
    pages: tuple[int, ...]
    image: StoredImage


@dataclass(frozen=True)
class Keyword:
    category: str
    term: str
    original: str


@dataclass(frozen=True)
class StorySpec:
    story_id: str
    magazine: str
    magazine_slug: str
    issue: str
    issue_key: str
    title: str
    summary: str | None
    byline: str | None
    section: str | None
    keywords: tuple[Keyword, ...]
    spreads: tuple[SpreadSpec, ...]
    content_hash: str

    @property
    def spread_count(self) -> int:
        return len(self.spreads)


@dataclass(frozen=True)
class IngestionResult:
    status: str  # added | updated | unchanged
    story_id: str
    revision: int
    content_hash: str
    spread_count: int
