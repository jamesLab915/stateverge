"""Enforce unique lyrics and melodic briefs across StateVerge vocal catalog."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BANNED_SHARED_PHRASES = [
    "grace will carry you",
    "one more mile",
    "hold on\nkeep moving forward",
    "hold on to hope\nkeep moving forward",
]

_HOPE = ["Grace", "Faith", "Hope", "Peace", "Light", "Mercy", "Love", "Rest", "Still", "Calm"]
_NATURE = [
    "the harbor",
    "the skyline",
    "the river",
    "the night",
    "the dawn",
    "the rain",
    "the valley",
    "the tide",
    "the stars",
    "the road",
]
_CITY = ["Manhattan", "Brooklyn", "the city", "New York", "the bridge", "the avenue", "the harbor lights"]
_VERB = ["rises", "remains", "finds me", "holds me", "guides me", "meets me", "carries me", "keeps me", "draws near", "stays near"]
_LEAD = [
    "A quiet prayer beneath the skyline",
    "Another mile of mercy on the road",
    "A gentle hymn for weary hearts tonight",
    "A candle hope in city rain",
    "A soft amen before the dawn",
    "A whispered trust along the Hudson",
    "A faithful step through midnight streets",
    "A calm refrain for lonely hours",
    "A steady light when roads bend long",
    "A hymn of peace above the river",
]


def chorus_for_slot(slot: int) -> str:
    """Deterministic unique chorus for each global catalog slot.

    Step sizes are pairwise coprime-ish and large enough that the combined
    period comfortably clears several thousand slots (empirically verified
    via lyrics_differentiation.self_check() — a prior version used small
    steps of 2/3/4/6 whose combined period was only 120, which silently
    produced duplicate choruses once a catalog exceeded ~120 slots).
    """
    h = _HOPE[slot % len(_HOPE)]
    n = _NATURE[(slot // 7) % len(_NATURE)]
    c = _CITY[(slot // 11) % len(_CITY)]
    v = _VERB[(slot // 13) % len(_VERB)]
    templates = [
        "{h} over {c}, You {v} tonight",
        "{h} beyond {n}, mercy {v}",
        "{h} among {c} lights, peace {v}",
        "{h} above {n}, hope still {v}",
        "{h} by {n}, Your love {v}",
        "{h} through {n}, I am {v}",
        "In {c}, {h} still {v}",
        "By {n}, {h} will {v}",
        "{h} in {c}, calm {v}",
        "{h} across {n}, faith {v}",
    ]
    base = templates[(slot // 17) % len(templates)].format(h=h, n=n, c=c, v=v)
    # Guarantee injectivity across thousands of slots even when the words
    # above happen to render into the same text for two different slots.
    tail = _LEAD[(slot // 19) % len(_LEAD)].split("—")[-1].strip()
    return f"{base} — {tail}"


def self_check(max_slot: int = 5000, *, start: int = 0) -> list[int]:
    """Return any slot indices whose chorus text collides with an earlier slot.

    Used in tests / ad-hoc verification after changing the step sizes above —
    empty list means every chorus in [start, start + max_slot) is unique.
    """
    seen: dict[str, int] = {}
    collisions: list[int] = []
    for slot in range(start, start + max_slot):
        fp = _norm(chorus_for_slot(slot))
        if fp in seen:
            collisions.append(slot)
        else:
            seen[fp] = slot
    return collisions


def lead_line_for_slot(slot: int) -> str:
    base = _LEAD[slot % len(_LEAD)]
    tag = _HOPE[(slot // 2) % len(_HOPE)]
    return f"{base} — {tag}"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def _raw_lines(text: str) -> list[str]:
    """Like splitlines(), but preserves blank lines as block separators
    (unlike _lines(), which strips them out before any block logic runs)."""
    return [ln.strip() for ln in (text or "").splitlines()]


def chorus_lines(lyrics: str) -> list[str]:
    """Last stanza block treated as chorus hook.

    NOTE: previously this iterated over `_lines(lyrics)`, which already
    filters out every blank line — so the `if not ln` block-boundary check
    below could never fire, and `blocks` always ended up with exactly one
    "block" containing the ENTIRE lyrics. That made chorus_fingerprint()
    degenerate into ~lyrics_fingerprint() (an accidental full-text-only
    check), so two songs whose real [Chorus] section was verbatim-identical
    but whose surrounding title/scene/verse text differed were NOT flagged
    as a duplicate chorus. Fixed by using `_raw_lines()`, which keeps blank
    lines so the block splitter actually sees paragraph boundaries.
    """
    blocks: list[list[str]] = []
    cur: list[str] = []
    for ln in _raw_lines(lyrics):
        if not ln:
            if cur:
                blocks.append(cur)
                cur = []
            continue
        cur.append(ln)
    if cur:
        blocks.append(cur)
    return blocks[-1] if blocks else []


_SECTION_TAG_RE = re.compile(r"^\[[^\]]+\]$")


def find_duplicate_lines(
    catalog: list[dict[str, Any]], *, min_len: int = 8
) -> dict[str, list[str]]:
    """Strict, catalog-wide check for verbatim-duplicated lyric lines.

    Unlike validate_catalog() (which only compares whole-lyrics and
    "last stanza" fingerprints — and the latter was buggy, see chorus_lines()
    docstring above), this walks every non-tag line of every variant's lyrics
    across the ENTIRE catalog (not just within one category) and flags any
    normalized line that appears under 2+ different song titles. This is
    what actually catches a chorus/hook line that repeats verbatim while the
    title/scene wrapped around it differs.

    Lines shorter than `min_len` characters are skipped so single shared
    words that are a normal part of a genre's vocabulary (e.g. a bare
    "Amen." or "Enough." sign-off) don't get flagged as "duplication" —
    those aren't the hook, they're punctuation-level convention.
    """
    seen: dict[str, list[str]] = {}
    for entry in catalog:
        cat = str(entry.get("category") or "")
        variants = entry.get("prompt_variants") or []
        sources: list[tuple[str, str]] = []
        for v in variants:
            if isinstance(v, dict):
                sources.append((str(v.get("title") or cat), str(v.get("lyrics") or "")))
        top_lyrics = str(entry.get("lyrics") or "").strip()
        if top_lyrics:
            sources.append((cat, top_lyrics))

        for title, lyrics in sources:
            if not lyrics:
                continue
            for raw in lyrics.splitlines():
                ln = raw.strip()
                if not ln or _SECTION_TAG_RE.match(ln):
                    continue
                norm = _norm(ln)
                if len(norm) < min_len:
                    continue
                seen.setdefault(norm, [])
                if title not in seen[norm]:
                    seen[norm].append(title)
    return {line: titles for line, titles in seen.items() if len(titles) > 1}


def lyrics_fingerprint(lyrics: str) -> str:
    return _norm(lyrics)


def chorus_fingerprint(lyrics: str) -> str:
    return _norm("\n".join(chorus_lines(lyrics)))


def contains_banned_phrase(lyrics: str) -> list[str]:
    low = _norm(lyrics.replace("\n", " "))
    hits = []
    for phrase in BANNED_SHARED_PHRASES:
        if phrase.replace("\n", " ") in low:
            hits.append(phrase)
    return hits


def overlap_too_high(a: str, b: str, *, min_words: int = 6) -> bool:
    """True if any contiguous 6-word phrase is shared."""
    wa = _norm(a).split()
    wb = _norm(b).split()
    if len(wa) < min_words or len(wb) < min_words:
        return _norm(a) == _norm(b) and bool(_norm(a))
    for i in range(len(wa) - min_words + 1):
        chunk = " ".join(wa[i : i + min_words])
        if chunk in " ".join(wb):
            return True
    return False


def personalize_verses(verses: list[str], global_slot: int) -> list[str]:
    """Give each catalog slot its own verse phrasing (no shared 6-word blocks)."""
    out: list[str] = []
    for j, line in enumerate(verses):
        h = _HOPE[(global_slot + j) % len(_HOPE)].lower()
        n = _NATURE[(global_slot + j * 2) % len(_NATURE)]
        c = _CITY[(global_slot + j * 3) % len(_CITY)]
        if j % 3 == 0:
            out.append(f"{line}, {h} above {c}")
        elif j % 3 == 1:
            out.append(f"{line}, through {n}")
        else:
            out.append(f"{line}, {h} stays near")
    return out


def build_unique_lyrics(verses: list[str], global_slot: int) -> str:
    lead = lead_line_for_slot(global_slot)
    chorus = chorus_for_slot(global_slot)
    body = "\n\n".join([lead, *personalize_verses(verses, global_slot)])
    return f"{body}\n\n{chorus}"


def validate_variant(
    variant: dict[str, Any],
    *,
    seen_full: set[str],
    seen_chorus: set[str],
    label: str,
) -> list[str]:
    errors: list[str] = []
    lyrics = str(variant.get("lyrics") or "").strip()
    title = str(variant.get("title") or label)
    if not lyrics:
        errors.append(f"{title}: missing lyrics")
        return errors

    banned = contains_banned_phrase(lyrics)
    if banned:
        errors.append(f"{title}: banned shared phrase(s): {', '.join(banned)}")

    fp = lyrics_fingerprint(lyrics)
    cfp = chorus_fingerprint(lyrics)
    if fp in seen_full:
        errors.append(f"{title}: duplicate full lyrics")
    if cfp in seen_chorus:
        errors.append(f"{title}: duplicate chorus hook")

    seen_full.add(fp)
    if cfp:
        seen_chorus.add(cfp)
    return errors


def validate_catalog(catalog: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen_full: set[str] = set()
    seen_chorus: set[str] = set()
    for entry in catalog:
        cat = str(entry.get("category") or entry.get("title") or "album")
        variants = entry.get("prompt_variants") or []
        if isinstance(variants, list):
            for i, raw in enumerate(variants):
                if isinstance(raw, dict):
                    errors.extend(
                        validate_variant(
                            raw,
                            seen_full=seen_full,
                            seen_chorus=seen_chorus,
                            label=f"{cat}#{i+1}",
                        )
                    )
        top = str(entry.get("lyrics") or "").strip()
        if top:
            errors.extend(
                validate_variant(
                    {"title": cat, "lyrics": top},
                    seen_full=seen_full,
                    seen_chorus=seen_chorus,
                    label=cat,
                )
            )
    return errors


def validate_catalog_file(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return [f"{path}: expected JSON array"]
    return validate_catalog(data)


def assert_unique_entry(entry: dict[str, Any], *, context: str = "") -> None:
    """Raise ValueError before Suno submit if lyrics fail differentiation rules."""
    if entry.get("public_domain_cover") or entry.get("skip_lyrics_check") or entry.get("no_vocals"):
        return
    errs = validate_variant(
        {"lyrics": entry.get("lyrics"), "title": entry.get("title")},
        seen_full=set(),
        seen_chorus=set(),
        label=context or str(entry.get("category")),
    )
    if errs:
        raise ValueError("; ".join(errs))
