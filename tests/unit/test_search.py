from __future__ import annotations

from app.services.search import (
    Concept,
    StoryDoc,
    filter_documents,
    match_quality,
    parse_query,
    rank,
    score,
    similar_documents,
    similarity,
)
from app.services.text import slugify


def doc(story_id: str, keywords: list[tuple[str, str]], **overrides) -> StoryDoc:
    magazine = overrides.get("magazine", "Demo Editorial")
    issue = overrides.get("issue", "2026-01")
    return StoryDoc(
        story_id=story_id,
        title=overrides.get("title", ""),
        summary=overrides.get("summary", ""),
        magazine=magazine,
        magazine_slug=slugify(magazine),
        issue=issue,
        issue_key=slugify(issue),
        keywords=tuple(keywords),
    )


DESIGN = [
    ("colour", "black and white"),
    ("typography", "oversized"),
    ("layout", "asymmetric"),
]
WARM = [("colour", "warm"), ("imagery", "collage")]


def test_parse_query_splits_phrases_and_terms():
    concepts = parse_query('black and white, "pull quotes" oversized')
    assert [concept.text for concept in concepts] == [
        "black and white",
        "pull quotes",
        "oversized",
    ]


def test_parse_query_deduplicates_and_ignores_empty_input():
    assert [concept.text for concept in parse_query("Minimal, minimal, ,")] == ["minimal"]
    assert parse_query("") == ()
    assert parse_query(None) == ()


def test_synonyms_match_exactly():
    concept = parse_query("black and white")[0]
    assert match_quality(concept, "monochrome") == 2
    assert match_quality(concept, "b&w") == 2


def test_partial_matches_are_token_aware():
    concept = parse_query("oversized")[0]
    assert match_quality(concept, "oversized serif") == 1
    # Substring inside another word is not a match: "art" must not match "party".
    assert match_quality(parse_query("art")[0], "party") == 0


def test_design_keywords_score_higher_than_metadata():
    design_score, design_coverage = score(doc("a", DESIGN), parse_query("black and white"))
    partial_metadata, partial_coverage = score(
        doc("b", [], title="Black and white stories"), parse_query("black and white")
    )
    exact_metadata, _ = score(
        doc("c", [], title="Black and white"), parse_query("black and white")
    )
    assert design_score == 3.0
    assert partial_metadata == 0.5
    assert exact_metadata == 1.0
    assert design_coverage == partial_coverage == 1


def test_format_keywords_are_weaker_than_design_keywords():
    other, _ = score(doc("a", [("format", "feature")]), parse_query("feature"))
    design, _ = score(doc("b", [("mood", "feature")]), parse_query("feature"))
    assert other == 2.0
    assert design == 3.0


def test_each_concept_counts_at_most_once():
    total, coverage = score(doc("a", DESIGN), parse_query("black and white, white"))
    # "white" is already inside the first concept; it still adds one partial match.
    assert coverage == 2
    assert total <= 3.0 + 3.0


def test_rank_prefers_broader_coverage_then_score():
    documents = [
        doc("one", DESIGN),
        doc("two", DESIGN + [("mood", "dramatic")]),
        doc("three", WARM),
    ]
    ranked = rank(documents, parse_query("black and white, dramatic"), seed="seed")
    assert [row.story_id for row in ranked][:2] == ["two", "one"]
    assert ranked[-1].story_id == "three"


def test_rank_keeps_zero_score_stories_and_is_stable():
    documents = [doc("a", WARM), doc("b", DESIGN), doc("c", [])]
    first = rank(documents, parse_query("black and white"), seed="seed")
    second = rank(list(reversed(documents)), parse_query("black and white"), seed="seed")
    assert [row.story_id for row in first] == [row.story_id for row in second]
    assert first[0].story_id == "b"
    assert {row.story_id for row in first} == {"a", "b", "c"}


def test_unqueried_browse_is_seeded_but_stable():
    documents = [doc(f"story-{index}", WARM) for index in range(6)]
    one = [row.story_id for row in rank(documents, (), seed="alpha")]
    two = [row.story_id for row in rank(documents, (), seed="alpha")]
    other = [row.story_id for row in rank(documents, (), seed="beta")]
    assert one == two
    assert one != other


def test_filters_restrict_the_eligible_library():
    documents = [
        doc("a", WARM, magazine="Demo", issue="2026-01"),
        doc("b", WARM, magazine="Demo", issue="2026-02"),
        doc("c", WARM, magazine="Other", issue="2026-01"),
    ]
    assert [item.story_id for item in filter_documents(documents, magazine="demo")] == ["a", "b"]
    assert [
        item.story_id
        for item in filter_documents(documents, magazine="demo", issue="2026-02")
    ] == ["b"]


def test_similarity_uses_weighted_design_overlap():
    left = doc("a", DESIGN)
    right = doc("b", DESIGN)
    assert similarity(left, right) == 1.0
    assert similarity(left, doc("c", WARM)) == 0.0


def test_similar_excludes_self_and_stories_without_design_overlap():
    documents = [doc("a", DESIGN), doc("b", DESIGN[:1]), doc("c", WARM)]
    ranked = similar_documents(documents, "a", seed="seed")
    assert [row.story_id for row in ranked] == ["b"]
