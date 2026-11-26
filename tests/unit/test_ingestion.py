from __future__ import annotations

import json

import pytest

from app.services.ingestion import (
    IngestionError,
    _keyword_objects,
    parse_metadata,
    safe_filename,
)


def metadata(**overrides) -> dict:
    payload = {
        "schema_version": 1,
        "id": "wired-uk_2021-03_story_001",
        "magazine": "WIRED UK",
        "issue": "2021-03",
        "title": "The Quiet Machine",
        "spreads": [
            {"id": "spread_01", "file": "spread_01.avif", "order": 1, "pages": [12, 13]},
            {"id": "spread_02", "file": "spread_02.avif", "order": 2},
        ],
        "keywords": {
            "colour": ["black and white", "Black and White"],
            "mood": ["dramatic"],
        },
    }
    payload.update(overrides)
    return payload


def parse(payload: dict, *, max_spreads: int = 10) -> dict:
    return parse_metadata(json.dumps(payload), max_spreads=max_spreads)


def test_valid_metadata_is_normalised():
    parsed = parse(metadata())
    assert parsed["id"] == "wired-uk_2021-03_story_001"
    assert parsed["spreads"][0]["pages"] == [12, 13]
    assert parsed["spreads"][1]["pages"] == []
    assert parsed["summary"] is None
    assert parsed["keywords"]["colour"] == ["black and white", "Black and White"]


def test_categories_are_slugged():
    parsed = parse(metadata(keywords={"Colour Palette": ["warm"]}))
    assert list(parsed["keywords"]) == ["colour-palette"]


def test_invalid_json_is_rejected():
    with pytest.raises(IngestionError, match="not valid JSON"):
        parse_metadata("not json", max_spreads=10)


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"schema_version": 2}, "schema_version"),
        ({"id": "Wired Story"}, "id"),
        ({"id": ""}, "id"),
        ({"title": "   "}, "title"),
        ({"spreads": []}, "spreads"),
        (
            {
                "spreads": [
                    {"id": "a", "file": "a.avif", "order": 1},
                    {"id": "a", "file": "b.avif", "order": 2},
                ]
            },
            "Duplicate spread id",
        ),
        (
            {
                "spreads": [
                    {"id": "a", "file": "a.avif", "order": 1},
                    {"id": "b", "file": "b.avif", "order": 3},
                ]
            },
            "contiguous",
        ),
        (
            {
                "spreads": [
                    {"id": "a", "file": "a.avif", "order": 1},
                    {"id": "b", "file": "a.avif", "order": 2},
                ]
            },
            "Duplicate file name",
        ),
        ({"spreads": [{"id": "a", "file": "../a.avif", "order": 1}]}, "Unsafe file name"),
        (
            {
                "spreads": [
                    {
                        "id": "a",
                        "file": "a.avif",
                        "order": 1,
                        "pages": list(range(1, 22)),
                    }
                ]
            },
            "pages",
        ),
        ({"keywords": ["not", "a", "dict"]}, "keywords"),
        ({"keywords": {"mood": "dramatic"}}, "keywords.mood"),
        ({"keywords": {"mood": [42]}}, "non-string"),
    ],
)
def test_invalid_metadata_is_rejected(overrides, message):
    with pytest.raises(IngestionError, match=message):
        parse(metadata(**overrides))


def test_spread_count_limit_is_enforced():
    spreads = [
        {"id": f"spread_{index}", "file": f"spread_{index}.avif", "order": index}
        for index in range(1, 4)
    ]
    with pytest.raises(IngestionError) as error:
        parse(metadata(spreads=spreads), max_spreads=2)
    assert error.value.status_code == 413


def test_keyword_terms_are_deduplicated_after_normalisation():
    keywords = _keyword_objects(
        {"colour": ["Black and White", "black and  white"], "mood": ["  Dramatic! "]}
    )
    assert {(keyword.category, keyword.term) for keyword in keywords} == {
        ("colour", "black and white"),
        ("mood", "dramatic"),
    }


@pytest.mark.parametrize("name", ["../x.avif", "a/b.avif", "a\\b.avif", "", "..", "."])
def test_safe_filename_rejects_paths(name):
    with pytest.raises(IngestionError):
        safe_filename(name)


def test_safe_filename_accepts_a_plain_name():
    assert safe_filename("spread_01.avif") == "spread_01.avif"
