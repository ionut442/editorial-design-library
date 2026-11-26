"""Text normalisation shared by ingestion, storage and (later) search.

One definition keeps the stored keyword terms, the content hash and the search
index in agreement.
"""

from __future__ import annotations

import re
import unicodedata

_WHITESPACE = re.compile(r"\s+")
_EDGE_PUNCTUATION = re.compile(r"^[\W_]+|[\W_]+$", re.UNICODE)
_SLUG_SEPARATORS = re.compile(r"[^a-z0-9]+")


def normalise_term(value: str) -> str:
    """Casefold, collapse whitespace and trim edge punctuation."""
    folded = unicodedata.normalize("NFKC", value).casefold()
    collapsed = _WHITESPACE.sub(" ", folded).strip()
    return _EDGE_PUNCTUATION.sub("", collapsed)


def slugify(value: str, *, fallback: str = "default") -> str:
    """A stable lowercase key for magazines, issues and categories."""
    ascii_value = (
        unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    )
    slug = _SLUG_SEPARATORS.sub("-", ascii_value.lower()).strip("-")
    return slug or fallback
