from __future__ import annotations

import json

from PIL import Image

from tools.import_magazines import canonical


def test_canonical_derives_story_ids_and_page_ranges(tmp_path):
    story_dir = tmp_path / "british-gq_2021-09" / "story_04_rimac-nevera"
    story_dir.mkdir(parents=True)
    for name in ("spread_02.jpg", "spread_01.jpg"):
        Image.new("RGB", (40, 30), (10, 20, 30)).save(story_dir / name, format="JPEG")
    (story_dir / "story.json").write_text(
        json.dumps(
            {
                "magazine": "British GQ",
                "issue": "September 2021",
                "title": "The 1,914bhp Rimac Nevera",
                "section": "Motoring",
                "byline": "Jason Barlow",
                "pages": [88, 89, 90, 91],
                "spread_pages": [[88, 89], [90, 91]],
                "summary": "A first drive.",
                "keywords": {"colour": ["orange"], "source": ["british gq"]},
            }
        ),
        encoding="utf-8",
    )

    metadata, images = canonical(story_dir)

    assert metadata["id"] == "british-gq_2021-09_story_04"
    assert metadata["magazine"] == "British GQ"
    assert metadata["issue"] == "September 2021"
    assert [path.name for path in images] == ["spread_01.jpg", "spread_02.jpg"]
    assert metadata["spreads"] == [
        {"id": "spread_01", "order": 1, "file": "spread_01.jpg", "pages": [88, 89]},
        {"id": "spread_02", "order": 2, "file": "spread_02.jpg", "pages": [90, 91]},
    ]
    assert metadata["keywords"] == {"colour": ["orange"], "source": ["british gq"]}
    assert metadata["schema_version"] == 1
