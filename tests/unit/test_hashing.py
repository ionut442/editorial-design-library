from __future__ import annotations

from app.services.hashing import canonical_metadata, content_hash

BASE = {
    "schema_version": 1,
    "id": "wired-uk_2021-03_story_001",
    "magazine": "WIRED UK",
    "issue": "2021-03",
    "title": "The Quiet Machine",
    "spreads": [
        {"id": "spread_01", "file": "spread_01.avif", "order": 1, "pages": [12, 13]},
        {"id": "spread_02", "file": "spread_02.avif", "order": 2},
    ],
    "keywords": {"colour": ["black and white"], "mood": ["dramatic"]},
}

HASHES = [("spread_01", "a" * 64), ("spread_02", "b" * 64)]


def test_hash_is_stable_for_equivalent_metadata():
    equivalent = {
        **BASE,
        "title": "  The Quiet Machine  ",
        "keywords": {"mood": ["  Dramatic "], "colour": ["black and white"]},
        "spreads": [BASE["spreads"][1], BASE["spreads"][0]],
    }
    assert content_hash(BASE, HASHES) == content_hash(
        equivalent, list(reversed(HASHES))
    )


def test_hash_changes_with_metadata():
    changed = {**BASE, "title": "A Different Story"}
    assert content_hash(BASE, HASHES) != content_hash(changed, HASHES)


def test_hash_changes_with_image_bytes():
    changed = [("spread_01", "c" * 64), ("spread_02", "b" * 64)]
    assert content_hash(BASE, HASHES) != content_hash(BASE, changed)


def test_canonical_metadata_trims_and_sorts():
    canonical = canonical_metadata(
        {**BASE, "title": "  Title  ", "keywords": {"Mood": ["Quiet", "quiet"]}}
    )
    assert canonical["title"] == "Title"
    assert canonical["keywords"] == {"mood": ["quiet"]}
    assert [spread["order"] for spread in canonical["spreads"]] == [1, 2]


def test_missing_order_defaults_to_position():
    canonical = canonical_metadata(
        {
            **BASE,
            "spreads": [
                {"id": "spread_01", "file": "a.avif"},
                {"id": "spread_02", "file": "b.avif"},
            ],
        }
    )
    assert [spread["order"] for spread in canonical["spreads"]] == [1, 2]
