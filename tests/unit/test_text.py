from __future__ import annotations

import pytest

from app.services.text import normalise_term, slugify


@pytest.mark.parametrize(
    "value,expected",
    [
        ("Black and White", "black and white"),
        ("  OVERSIZED  ", "oversized"),
        ("Pull   quotes", "pull quotes"),
        ("\u201cPull quotes\u201d", "pull quotes"),
        ("", ""),
    ],
)
def test_normalise_term(value, expected):
    assert normalise_term(value) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        ("WIRED UK", "wired-uk"),
        ("2021-03", "2021-03"),
        ("Caf\u00e9", "cafe"),
        ("!!!", "default"),
    ],
)
def test_slugify(value, expected):
    assert slugify(value) == expected
