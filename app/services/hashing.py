"""Deterministic content hashing for stories.

The hash covers the canonical metadata plus the SHA-256 of every ordered spread
image. Server-generated values (timestamps, revisions, storage paths) are
excluded, so an identical re-upload is a no-op and a real change is detectable.
The upload client imports this module, which keeps client and server agreement
exact instead of re-implementing the rule.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from app.services.text import normalise_term, slugify

CHUNK_SIZE = 1024 * 1024
OPTIONAL_TEXT_FIELDS = ("summary", "byline", "section")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_metadata(raw: Mapping[str, Any]) -> dict[str, Any]:
    """The metadata form that is hashed: trimmed, sorted and normalised."""
    def order_of(entry: Mapping[str, Any], index: int) -> int:
        return int(entry.get("order", index + 1))

    entries = sorted(
        enumerate(raw["spreads"]), key=lambda pair: order_of(pair[1], pair[0])
    )
    spreads = [
        {
            "id": str(spread["id"]).strip(),
            "order": order_of(spread, index),
            "pages": [int(page) for page in (spread.get("pages") or [])],
        }
        for index, spread in entries
    ]

    keywords: dict[str, list[str]] = {}
    for category, terms in (raw.get("keywords") or {}).items():
        category_key = slugify(str(category))
        normalised = {
            normalise_term(str(term)) for term in terms if normalise_term(str(term))
        }
        if normalised:
            keywords.setdefault(category_key, [])
            keywords[category_key] = sorted(set(keywords[category_key]) | normalised)

    canonical: dict[str, Any] = {
        "schema_version": int(raw.get("schema_version", 1)),
        "id": str(raw["id"]).strip(),
        "magazine": str(raw["magazine"]).strip(),
        "issue": str(raw["issue"]).strip(),
        "title": str(raw["title"]).strip(),
        "spreads": spreads,
        "keywords": {key: keywords[key] for key in sorted(keywords)},
    }
    for field in OPTIONAL_TEXT_FIELDS:
        canonical[field] = str(raw.get(field) or "").strip()
    return canonical


def content_hash(
    raw: Mapping[str, Any], spread_hashes: Sequence[tuple[str, str]]
) -> str:
    """SHA-256 over canonical metadata and the ordered image digests."""
    payload = json.dumps(
        canonical_metadata(raw),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(payload)
    digest.update(b"\n")
    for spread_id, sha256 in sorted(spread_hashes, key=lambda item: item[0]):
        digest.update(f"{spread_id}:{sha256}\n".encode("utf-8"))
    return digest.hexdigest()
