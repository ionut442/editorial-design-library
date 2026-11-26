"""Deterministic keyword ranking and design-keyword similarity.

Every scoring constant lives here. The weights are the plan's starting baseline;
they are tuned against real content, not invented per request.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from typing import Iterable, Sequence

from app.services.text import normalise_term, slugify

DESIGN_CATEGORIES = frozenset(
    {
        "imagery",
        "colour",
        "typography",
        "layout",
        "composition",
        "elements",
        "mood",
    }
)
WEAK_CATEGORIES = frozenset({"format", "subject"})
METADATA_CATEGORIES = frozenset({"source"})

EXACT_DESIGN = 3.0
PARTIAL_DESIGN = 1.5
EXACT_KEYWORD = 2.0
PARTIAL_KEYWORD = 1.0
EXACT_METADATA = 1.0
PARTIAL_METADATA = 0.5

SIMILARITY_WEIGHTS = {"format": 1.0, "subject": 0.5}
DEFAULT_SIMILARITY_WEIGHT = 3.0

SYNONYMS: dict[str, set[str]] = {
    "black and white": {"monochrome", "b&w", "grayscale", "greyscale"},
    "monochrome": {"black and white", "b&w", "grayscale", "greyscale"},
    "full bleed": {"full-bleed", "fullbleed"},
    "negative space": {"white space", "whitespace"},
    "pull quotes": {"pull quote", "pullquote"},
    "typography": {"type"},
    "asymmetric": {"asymmetrical"},
    "oversized": {"oversize"},
    "collage": {"montage"},
    "portrait": {"portraiture"},
}

_QUOTED = re.compile(r'"([^"]+)"')

KNOWN_PHRASES = frozenset(SYNONYMS) | frozenset(
    variant for values in SYNONYMS.values() for variant in values
)


@dataclass(frozen=True)
class Concept:
    text: str
    variants: frozenset[str]


@dataclass(frozen=True)
class StoryDoc:
    story_id: str
    title: str
    summary: str
    magazine: str
    magazine_slug: str
    issue: str
    issue_key: str
    keywords: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Ranked:
    story_id: str
    score: float
    coverage: int


def _variants(text: str) -> frozenset[str]:
    variants = {text} | SYNONYMS.get(text, set())
    for key, values in SYNONYMS.items():
        if text in values:
            variants.add(key)
    return frozenset(variants)


def _concept(raw: str) -> Concept | None:
    text = normalise_term(raw)
    if not text:
        return None
    return Concept(text=text, variants=_variants(text))


def _split_terms(text: str) -> list[str]:
    """Greedily keep known multi-word phrases together, split the rest."""
    tokens = text.split()
    pieces: list[str] = []
    index = 0
    while index < len(tokens):
        matched = None
        for size in (3, 2):
            candidate = " ".join(tokens[index : index + size])
            if len(tokens) - index >= size and candidate in KNOWN_PHRASES:
                matched = candidate
                break
        if matched:
            pieces.append(matched)
            index += len(matched.split())
        else:
            pieces.append(tokens[index])
            index += 1
    return pieces


def parse_query(raw: str | None) -> tuple[Concept, ...]:
    """Split a query into concepts: quoted phrases, known phrases and terms."""
    if not raw:
        return ()
    concepts: dict[str, Concept] = {}

    def add(value: str) -> None:
        concept = _concept(value)
        if concept is not None:
            concepts.setdefault(concept.text, concept)

    for chunk in raw.split(","):
        for phrase in _QUOTED.findall(chunk):
            add(phrase)
        remainder = _QUOTED.sub(" ", chunk)
        for piece in _split_terms(normalise_term(remainder)):
            add(piece)
    return tuple(concepts.values())


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(token for token in text.split() if token)


def _contains_phrase(haystack: str, needle: str) -> bool:
    """Whole-word phrase containment, so `art` never matches inside `party`."""
    haystack_tokens = _tokens(haystack)
    needle_tokens = _tokens(needle)
    if not needle_tokens or len(needle_tokens) > len(haystack_tokens):
        return False
    width = len(needle_tokens)
    for start in range(len(haystack_tokens) - width + 1):
        if haystack_tokens[start : start + width] == needle_tokens:
            return True
    return False


def _phrase_overlap(left: str, right: str) -> bool:
    if len(left) <= 2 or len(right) <= 2:
        return False
    return _contains_phrase(left, right) or _contains_phrase(right, left)


def _token_overlap(left: str, right: str) -> bool:
    shared = {token for token in set(_tokens(left)) & set(_tokens(right)) if len(token) >= 3}
    return bool(shared)


def match_quality(concept: Concept, term: str) -> int:
    """2 = exact or synonym, 1 = meaningful partial, 0 = no match."""
    term = normalise_term(term)
    if not term:
        return 0
    if concept.variants & _variants(term):
        return 2
    if _phrase_overlap(concept.text, term) or _token_overlap(concept.text, term):
        return 1
    return 0


def load_documents(connection: sqlite3.Connection) -> list[StoryDoc]:
    stories = connection.execute(
        """
        SELECT s.id, s.title, COALESCE(s.summary, '') AS summary,
               i.label AS issue, i.issue_key, m.name AS magazine, m.slug AS magazine_slug
        FROM stories s
        JOIN issues i ON i.id = s.issue_id
        JOIN magazines m ON m.id = i.magazine_id
        WHERE s.deleted_at IS NULL
        ORDER BY s.id
        """
    ).fetchall()

    grouped: dict[str, list[tuple[str, str]]] = {}
    for row in connection.execute(
        "SELECT story_id, category, term FROM story_keywords"
    ):
        grouped.setdefault(row["story_id"], []).append((row["category"], row["term"]))

    return [
        StoryDoc(
            story_id=row["id"],
            title=row["title"],
            summary=row["summary"],
            magazine=row["magazine"],
            magazine_slug=row["magazine_slug"],
            issue=row["issue"],
            issue_key=row["issue_key"],
            keywords=tuple(grouped.get(row["id"], [])),
        )
        for row in stories
    ]


def filter_documents(
    documents: Iterable[StoryDoc],
    *,
    magazine: str | None = None,
    issue: str | None = None,
) -> list[StoryDoc]:
    """Magazine/issue filters restrict the eligible library, independently of ranking."""
    magazine = slugify(magazine) if magazine else None
    issue = slugify(issue) if issue else None
    return [
        document
        for document in documents
        if (magazine is None or document.magazine_slug == magazine)
        and (issue is None or document.issue_key == issue)
    ]


def score(document: StoryDoc, concepts: Sequence[Concept]) -> tuple[float, int]:
    """Total score and concept coverage; each concept counts at most once."""
    total = 0.0
    covered = 0
    for concept in concepts:
        best = 0.0
        for category, term in document.keywords:
            quality = match_quality(concept, term)
            if not quality:
                continue
            if category in METADATA_CATEGORIES:
                weight = EXACT_METADATA if quality == 2 else PARTIAL_METADATA
            elif category in DESIGN_CATEGORIES:
                weight = EXACT_DESIGN if quality == 2 else PARTIAL_DESIGN
            else:
                weight = EXACT_KEYWORD if quality == 2 else PARTIAL_KEYWORD
            best = max(best, weight)
        for field in (document.title, document.summary, document.magazine, document.issue):
            quality = match_quality(concept, field)
            if quality:
                weight = EXACT_METADATA if quality == 2 else PARTIAL_METADATA
                best = max(best, weight)
        total += best
        if best:
            covered += 1
    return total, covered


def _stable_key(seed: str, query: str, story_id: str) -> str:
    return hashlib.sha256(f"{seed}\x1f{query}\x1f{story_id}".encode("utf-8")).hexdigest()


def rank(
    documents: Iterable[StoryDoc], concepts: Sequence[Concept], *, seed: str
) -> list[Ranked]:
    """Rank the whole eligible library, including zero-score stories."""
    query_key = " ".join(concept.text for concept in concepts)
    rows = []
    for document in documents:
        total, covered = score(document, concepts)
        rows.append(
            (
                document.story_id,
                total,
                covered,
                _stable_key(seed, query_key, document.story_id),
            )
        )
    if concepts:
        rows.sort(key=lambda row: (-row[2], -row[1], row[3]))
    else:
        rows.sort(key=lambda row: row[3])
    return [Ranked(story_id=row[0], score=row[1], coverage=row[2]) for row in rows]


def _grouped(document: StoryDoc) -> dict[str, set[str]]:
    grouped: dict[str, set[str]] = {}
    for category, term in document.keywords:
        grouped.setdefault(category, set()).add(term)
    return grouped


def _weight(category: str) -> float:
    return SIMILARITY_WEIGHTS.get(category, DEFAULT_SIMILARITY_WEIGHT)


def has_shared_design(left: StoryDoc, right: StoryDoc) -> bool:
    a, b = _grouped(left), _grouped(right)
    return any(a.get(category, set()) & b.get(category, set()) for category in DESIGN_CATEGORIES)


def similarity(left: StoryDoc, right: StoryDoc) -> float:
    """Weighted Jaccard over design, format and subject keyword sets."""
    a, b = _grouped(left), _grouped(right)
    numerator = 0.0
    denominator = 0.0
    for category in set(a) | set(b):
        weight = _weight(category)
        left_terms = a.get(category, set())
        right_terms = b.get(category, set())
        numerator += weight * len(left_terms & right_terms)
        denominator += weight * len(left_terms | right_terms)
    return numerator / denominator if denominator else 0.0


def similar_documents(
    documents: Iterable[StoryDoc], story_id: str, *, seed: str
) -> list[Ranked]:
    """Stories with at least one shared design signal, most similar first."""
    by_id = {document.story_id: document for document in documents}
    target = by_id.get(story_id)
    if target is None:
        return []
    rows = []
    for document in documents:
        if document.story_id == story_id:
            continue
        if not has_shared_design(target, document):
            continue
        value = similarity(target, document)
        if value <= 0:
            continue
        rows.append(
            (document.story_id, value, _stable_key(seed, "similar", document.story_id))
        )
    rows.sort(key=lambda row: (-row[1], row[2]))
    return [Ranked(story_id=row[0], score=row[1], coverage=0) for row in rows]


def search_library(
    connection: sqlite3.Connection,
    *,
    query: str | None,
    seed: str,
    magazine: str | None = None,
    issue: str | None = None,
    limit: int,
    offset: int,
) -> tuple[list[Ranked], int]:
    """One page of the ranked library plus the total eligible story count."""
    documents = filter_documents(
        load_documents(connection), magazine=magazine, issue=issue
    )
    ranked = rank(documents, parse_query(query), seed=seed)
    return ranked[offset : offset + limit], len(ranked)


def similar_page(
    connection: sqlite3.Connection,
    story_id: str,
    *,
    seed: str,
    limit: int,
    offset: int,
) -> tuple[list[Ranked], int]:
    ranked = similar_documents(load_documents(connection), story_id, seed=seed)
    return ranked[offset : offset + limit], len(ranked)
