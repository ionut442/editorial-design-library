from __future__ import annotations

import re

from tests.conftest import seed_library, sign_in

DESIGN = {"colour": ["black and white"], "typography": ["oversized"], "layout": ["asymmetric"]}
WARM = {"colour": ["warm"], "imagery": ["collage"]}
UNRELATED = {"colour": ["muted"], "subject": ["cities"]}


def test_explore_page_shows_cards_without_source_captions(client, tmp_path):
    seed_library(
        client,
        tmp_path,
        [
            {"title": "First Story", "keywords": DESIGN},
            {"title": "Second Story", "keywords": WARM},
        ],
    )
    sign_in(client)

    page = client.get("/")
    assert page.status_code == 200
    assert page.text.count('class="card"') == 2
    cards = re.findall(r'<article class="card".*?</article>', page.text, re.S)
    assert len(cards) == 2
    text = [re.sub(r"<[^>]+>", " ", card) for card in cards]
    assert all("WIRED UK" not in card for card in text)
    assert all("2021-03" not in card for card in text)


def test_search_ranks_keyword_matches_first_and_keeps_every_story(client, tmp_path):
    created = seed_library(
        client,
        tmp_path,
        [
            {"title": "Monochrome", "keywords": DESIGN},
            {"title": "Warm Collage", "keywords": WARM},
        ],
    )
    sign_in(client)

    data = client.get("/api/items?q=black+and+white").json()
    assert data["total"] == 2
    assert data["items"][0]["id"] == created[0]["id"]
    assert {item["id"] for item in data["items"]} == {
        created[0]["id"],
        created[1]["id"],
    }
    assert data["items"][0]["score"] > data["items"][1]["score"]


def test_pagination_is_stable_and_disjoint(client, tmp_path):
    seed_library(client, tmp_path, [{"keywords": WARM} for _ in range(3)])
    sign_in(client)

    first = client.get("/api/items?limit=2&offset=0&seed=abc").json()
    second = client.get("/api/items?limit=2&offset=2&seed=abc").json()
    repeat = client.get("/api/items?limit=2&offset=0&seed=abc").json()

    assert len(first["items"]) == 2
    assert len(second["items"]) == 1
    assert {item["id"] for item in first["items"]}.isdisjoint(
        {item["id"] for item in second["items"]}
    )
    assert [item["id"] for item in repeat["items"]] == [
        item["id"] for item in first["items"]
    ]
    assert second["has_more"] is False


def test_magazine_and_issue_filters_are_independent(client, tmp_path):
    created = seed_library(
        client,
        tmp_path,
        [
            {"keywords": WARM, "overrides": {"issue": "2026-01"}},
            {"keywords": WARM, "overrides": {"issue": "2026-02"}},
            {"keywords": WARM, "overrides": {"magazine": "Other Review", "issue": "2026-01"}},
        ],
    )
    sign_in(client)

    by_magazine = client.get("/api/items?magazine=wired-uk").json()
    assert {item["id"] for item in by_magazine["items"]} == {
        created[0]["id"],
        created[1]["id"],
    }

    by_issue = client.get("/api/items?issue=2026-02").json()
    assert [item["id"] for item in by_issue["items"]] == [created[1]["id"]]

    combined = client.get("/api/items?magazine=other-review&issue=2026-01").json()
    assert [item["id"] for item in combined["items"]] == [created[2]["id"]]


def test_similar_excludes_the_current_story_and_unrelated_stories(client, tmp_path):
    created = seed_library(
        client,
        tmp_path,
        [
            {"title": "Target", "keywords": DESIGN},
            {"title": "Related", "keywords": DESIGN},
            {"title": "Unrelated", "keywords": UNRELATED},
        ],
    )
    sign_in(client)

    response = client.get(f"/api/items/{created[0]['id']}/similar")
    assert response.status_code == 200
    body = response.json()
    ids = [item["id"] for item in body["items"]]
    assert created[0]["id"] not in ids
    assert created[1]["id"] in ids
    assert created[2]["id"] not in ids


def test_magazines_endpoint_lists_issues_with_content(client, tmp_path):
    seed_library(client, tmp_path, [{"keywords": WARM}])
    sign_in(client)
    body = client.get("/api/magazines").json()
    assert body["magazines"][0]["slug"] == "wired-uk"
    assert body["magazines"][0]["issues"][0]["key"] == "2021-03"


def test_browse_api_requires_a_session(client):
    assert client.get("/api/items").status_code == 401
    assert client.get("/api/magazines").status_code == 401
    assert client.get("/api/collections").status_code == 401


def _gallery_seed(page) -> str:
    match = re.search(r'data-seed="([^"]+)"', page.text)
    assert match, "explore page is missing its seed"
    return match.group(1)


def test_explore_reuses_the_seed_when_the_page_is_reloaded(client, tmp_path):
    seed_library(client, tmp_path, [{"keywords": WARM} for _ in range(4)])
    sign_in(client)

    first = _gallery_seed(client.get("/"))
    second = _gallery_seed(client.get("/"))

    assert first == second


def test_explore_adopts_an_explicit_seed_and_keeps_it(client, tmp_path):
    seed_library(client, tmp_path, [{"keywords": WARM} for _ in range(4)])
    sign_in(client)

    assert _gallery_seed(client.get("/?seed=chosen")) == "chosen"
    assert _gallery_seed(client.get("/")) == "chosen"
