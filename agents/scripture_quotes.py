"""Scripture lines for StateVerge Music MV openings and Short captions."""
from __future__ import annotations

import random
import textwrap
from typing import Any

# Public-domain phrasing (KJV-style). Short enough for a 10s opening card.
SCRIPTURE_QUOTES: list[dict[str, Any]] = [
    {
        "text": "The Lord is my shepherd; I shall not want.",
        "reference": "Psalm 23:1",
        "themes": ["peace", "faith", "rest"],
    },
    {
        "text": "Be still, and know that I am God.",
        "reference": "Psalm 46:10",
        "themes": ["peace", "rest", "faith"],
    },
    {
        "text": "The Lord is near to the brokenhearted.",
        "reference": "Psalm 34:18",
        "themes": ["healing", "loneliness", "hope"],
    },
    {
        "text": "Cast all your anxiety on him, because he cares for you.",
        "reference": "1 Peter 5:7",
        "themes": ["healing", "hope", "quiet_strength"],
    },
    {
        "text": "Come to me, all who are weary, and I will give you rest.",
        "reference": "Matthew 11:28",
        "themes": ["rest", "healing", "hope"],
    },
    {
        "text": "For I know the plans I have for you, plans to give you hope.",
        "reference": "Jeremiah 29:11",
        "themes": ["hope", "starting_over", "growth"],
    },
    {
        "text": "The Lord will fight for you; you need only be still.",
        "reference": "Exodus 14:14",
        "themes": ["quiet_strength", "faith", "perseverance"],
    },
    {
        "text": "Do not be afraid, for I am with you.",
        "reference": "Isaiah 41:10",
        "themes": ["faith", "hope", "quiet_strength"],
    },
    {
        "text": "Weeping may endure for a night, but joy comes in the morning.",
        "reference": "Psalm 30:5",
        "themes": ["hope", "healing", "perseverance"],
    },
    {
        "text": "Trust in the Lord with all your heart.",
        "reference": "Proverbs 3:5",
        "themes": ["faith", "quiet_strength"],
    },
    {
        "text": "The Lord is my light and my salvation; whom shall I fear?",
        "reference": "Psalm 27:1",
        "themes": ["faith", "hope", "quiet_strength"],
    },
    {
        "text": "Wait for the Lord; be strong, and let your heart take courage.",
        "reference": "Psalm 27:14",
        "themes": ["perseverance", "hope", "quiet_strength"],
    },
    {
        "text": "God is our refuge and strength, a very present help in trouble.",
        "reference": "Psalm 46:1",
        "themes": ["faith", "quiet_strength", "healing"],
    },
    {
        "text": "Those who hope in the Lord will renew their strength.",
        "reference": "Isaiah 40:31",
        "themes": ["hope", "perseverance", "growth"],
    },
    {
        "text": "The steadfast love of the Lord never ceases.",
        "reference": "Lamentations 3:22",
        "themes": ["hope", "faith", "healing"],
    },
    {
        "text": "Peace I leave with you; my peace I give to you.",
        "reference": "John 14:27",
        "themes": ["peace", "rest", "healing"],
    },
    {
        "text": "For God so loved the world, that he gave his only Son.",
        "reference": "John 3:16",
        "themes": ["faith", "hope", "healing"],
    },
    {
        "text": "I can do all things through Christ who strengthens me.",
        "reference": "Philippians 4:13",
        "themes": ["perseverance", "quiet_strength", "growth"],
    },
    {
        "text": "The Lord is good, a stronghold in the day of trouble.",
        "reference": "Nahum 1:7",
        "themes": ["faith", "quiet_strength", "hope"],
    },
    {
        "text": "Let not your hearts be troubled. Believe in God.",
        "reference": "John 14:1",
        "themes": ["hope", "faith", "peace"],
    },
    {
        "text": "He heals the brokenhearted and binds up their wounds.",
        "reference": "Psalm 147:3",
        "themes": ["healing", "loneliness", "hope"],
    },
    {
        "text": "The Lord gives strength to his people; the Lord blesses his people with peace.",
        "reference": "Psalm 29:11",
        "themes": ["peace", "quiet_strength", "faith"],
    },
    {
        "text": "Create in me a clean heart, O God, and renew a right spirit within me.",
        "reference": "Psalm 51:10",
        "themes": ["starting_over", "growth", "healing"],
    },
    {
        "text": "If God is for us, who can be against us?",
        "reference": "Romans 8:31",
        "themes": ["faith", "quiet_strength", "hope"],
    },
    {
        "text": "Under his wings you will find refuge.",
        "reference": "Psalm 91:4",
        "themes": ["rest", "peace", "faith"],
    },
    {
        "text": "The Lord is gracious and merciful, slow to anger and abounding in steadfast love.",
        "reference": "Psalm 145:8",
        "themes": ["faith", "healing", "hope"],
    },
    {
        "text": "Seek the Lord and his strength; seek his presence continually.",
        "reference": "1 Chronicles 16:11",
        "themes": ["faith", "perseverance", "growth"],
    },
    {
        "text": "My grace is sufficient for you, for my power is made perfect in weakness.",
        "reference": "2 Corinthians 12:9",
        "themes": ["quiet_strength", "healing", "faith"],
    },
    {
        "text": "The Lord will keep you from all evil; he will keep your life.",
        "reference": "Psalm 121:7",
        "themes": ["faith", "peace", "rest"],
    },
    {
        "text": "Blessed are those who mourn, for they shall be comforted.",
        "reference": "Matthew 5:4",
        "themes": ["healing", "loneliness", "hope"],
    },
]

SCRIPTURE_QUOTES_ZH: list[dict[str, Any]] = [
    {"text": "耶和华是我的牧者，我必不至缺乏。", "reference": "诗篇 23:1", "themes": ["peace", "faith", "rest"]},
    {"text": "你们要休息，要知道我是神。", "reference": "诗篇 46:10", "themes": ["peace", "rest", "faith"]},
    {"text": "耶和华靠近伤心的人。", "reference": "诗篇 34:18", "themes": ["healing", "loneliness", "hope"]},
    {"text": "你们要将一切的忧虑卸给神，因为他顾念你们。", "reference": "彼得前书 5:7", "themes": ["healing", "hope"]},
    {"text": "凡劳苦担重担的人，可以到我这里来，我就使你们得安息。", "reference": "马太福音 11:28", "themes": ["rest", "healing"]},
    {"text": "我知道我向你们所怀的意念，是赐平安的意念。", "reference": "耶利米书 29:11", "themes": ["hope", "starting_over"]},
    {"text": "不要惧怕，因为我与你同在。", "reference": "以赛亚书 41:10", "themes": ["faith", "hope"]},
    {"text": "一宿虽然有哭泣，早晨便必欢呼。", "reference": "诗篇 30:5", "themes": ["hope", "healing"]},
    {"text": "你要专心仰赖耶和华，不可倚靠自己的聪明。", "reference": "箴言 3:5", "themes": ["faith", "quiet_strength"]},
    {"text": "耶和华是我的亮光，是我的拯救，我还怕谁呢？", "reference": "诗篇 27:1", "themes": ["faith", "hope"]},
    {"text": "神是我们的避难所，是我们随时的帮助。", "reference": "诗篇 46:1", "themes": ["faith", "quiet_strength"]},
    {"text": "但等候耶和华的，必重新得力。", "reference": "以赛亚书 40:31", "themes": ["hope", "perseverance"]},
    {"text": "耶和华的慈爱永不断绝。", "reference": "耶利米哀歌 3:22", "themes": ["hope", "faith"]},
    {"text": "我留下平安给你们，我将我的平安赐给你们。", "reference": "约翰福音 14:27", "themes": ["peace", "rest"]},
    {"text": "神爱世人，甚至将他的独生子赐给他们。", "reference": "约翰福音 3:16", "themes": ["faith", "hope"]},
    {"text": "我靠着那加给我力量的，凡事都能做。", "reference": "腓立比书 4:13", "themes": ["perseverance", "quiet_strength"]},
    {"text": "不要心里忧愁，你们信神，也当信我。", "reference": "约翰福音 14:1", "themes": ["hope", "faith"]},
    {"text": "他医伤心的人，裹他们的伤处。", "reference": "诗篇 147:3", "themes": ["healing", "loneliness"]},
    {"text": "在至高之处荣耀归与神，在地上平安归与他所喜悦的人。", "reference": "路加福音 2:14", "themes": ["peace", "faith"]},
    {"text": "你们可以放心，我已经胜了世界。", "reference": "约翰福音 16:33", "themes": ["hope", "quiet_strength"]},
]


def _pool_for_lang(lang: str) -> list[dict[str, Any]]:
    return SCRIPTURE_QUOTES_ZH if lang == "zh" else SCRIPTURE_QUOTES


def _pick_quote(*, seed_key: str, lang: str = "en", theme: str | None = None,
                salt: str = "scripture") -> dict[str, str]:
    rng = random.Random(hash(f"{salt}:{seed_key}:{theme or ''}:{lang}") & 0xFFFFFFFF)
    pool = _pool_for_lang(lang)
    theme_l = (theme or "").strip().lower()
    if theme_l:
        themed = [q for q in pool if theme_l in (q.get("themes") or [])]
        if themed:
            pool = themed
    quote = rng.choice(pool)
    text = str(quote["text"]).strip()
    ref = str(quote["reference"]).strip()
    return {"verse_line": text, "reference": ref}


def pick_scripture_caption(*, seed_key: str, variant: int = 0, lang: str = "en",
                           theme: str | None = None) -> dict[str, str]:
    """Pick verse + reference for a vertical Short caption."""
    picked = _pick_quote(
        seed_key=f"{seed_key}:v{variant}",
        lang=lang,
        theme=theme,
        salt="scripture_short",
    )
    verse = picked["verse_line"]
    ref = picked["reference"]
    return {
        "verse": verse,
        "reference": ref,
        "caption": f"{verse} {ref}",
    }


def wrap_scripture_lines(verse: str, reference: str, *, lang: str = "en") -> list[str]:
    """Format verse + chapter:verse for vertical Short burn (max 3 lines)."""
    if lang == "zh":
        lines: list[str] = []
        cur = ""
        for ch in verse:
            cur += ch
            if len(cur) >= 10:
                lines.append(cur)
                cur = ""
        if cur.strip():
            lines.append(cur.strip())
        lines = lines[:2]
        lines.append(reference)
        return lines[:3]
    verse_lines = textwrap.wrap(verse, width=22)[:2]
    verse_lines.append(reference)
    return verse_lines[:3]


def pick_scripture_opening(*, seed_key: str, theme: str | None = None,
                           lang: str = "en") -> dict[str, str]:
    """Pick one verse deterministically; returns opening_text with verse + reference lines."""
    picked = _pick_quote(seed_key=seed_key, lang=lang, theme=theme, salt="scripture")
    text = picked["verse_line"]
    ref = picked["reference"]
    opening_text = f"{text}\\N{ref}"
    return {
        "opening_text": opening_text,
        "verse_line": text,
        "reference": ref,
        "thumbnail_subtitle": text,
    }


def apply_opening_scripture(payload: dict[str, Any], *, seed_key: str, theme: str | None,
                            lang: str = "en") -> dict[str, Any]:
    """Replace opening_text with scripture verse + chapter:verse reference."""
    picked = pick_scripture_opening(seed_key=seed_key, theme=theme, lang=lang)
    out = dict(payload)
    out["opening_text"] = picked["opening_text"]
    out["thumbnail_subtitle"] = picked["thumbnail_subtitle"]
    out["scripture_reference"] = picked["reference"]
    out["scripture_verse"] = picked["verse_line"]
    src = str(out.get("source") or "fallback")
    if "scripture" not in src:
        out["source"] = f"{src}+scripture"
    return out
