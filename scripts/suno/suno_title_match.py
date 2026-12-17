"""Fuzzy title matching for Suno clip ↔ holiday manifest."""
from __future__ import annotations

import re
import unicodedata


def normalize_title(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def titles_match(expected: str, actual: str) -> bool:
    a = normalize_title(expected)
    b = normalize_title(actual)
    if not a or not b:
        return False
    if a == b:
        return True
    if a in b or b in a:
        return True
    # No word-set-overlap fallback: this catalog's titles all share a brand
    # prefix/suffix within a category (e.g. every EN stock title starts
    # "StateVerge Stock EN —", every ZH stock title ends "— StateVerge ZH
    # Stock"). That shared boilerplate dominates any word-overlap ratio
    # regardless of threshold (confirmed empirically: 309/185 title pairs
    # in the real catalog "matched" at an 0.75 bar), so word-overlap alone
    # is unsafe here — it would silently attribute the wrong song's audio
    # to the wrong title. Exact match and substring containment (above)
    # are the only safe fuzzy-match signals for this naming convention.
    return False


def best_title_match(expected: str, candidates: list[str]) -> int | None:
    for i, c in enumerate(candidates):
        if titles_match(expected, c):
            return i
    return None
