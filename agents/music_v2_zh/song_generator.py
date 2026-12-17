"""Generate unique Chinese song packages for StateVerge Music V2."""
from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

from agents.music_v2_zh.genres import EMOTION_TAGS, GENRE_IDS, GENRES, GenreSpec, get_genre
from agents.music_v2_zh.quotes import pick_quotes

_REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = _REPO / "config" / "stateverge_music_v2_zh.json"

_HOOKS = (
    "把夜色交给风",
    "在光里慢慢愈合",
    "向远方轻轻走去",
    "让心事停在这里",
    "等一场温柔的黎明",
    "把想念藏进海里",
    "在雨里学会沉默",
    "向明天伸出手",
    "把遗憾放得很轻",
    "在星光下安息",
    "让城市听见心跳",
    "把答案留给时间",
    "在风里找回自己",
    "把故事写进夜里",
    "向彼岸轻轻挥手",
)

_IMAGERY_LINES = {
    "verse": [
        "{img1}缓缓落下，{img2}还在远处发亮",
        "我走过{img1}，把{img2}留在身后",
        "{img1}很轻，{img2}却很重",
        "窗外的{img1}，像没说完的{img2}",
        "{img1}沉默着，{img2}慢慢靠近",
    ],
    "pre_chorus": [
        "如果{img1}能听懂，{img2}就不必追问",
        "我把{img1}握在手里，等{img2}回来",
        "在{img1}与{img2}之间，我学会等待",
    ],
    "chorus": [
        "{hook}，{img1}为我亮着\n{hook}，{img2}还在路上",
        "就让{img1}作证，{img2}不会走远\n{hook}，把心轻轻放下",
        "{hook}\n{img1}很深，{img2}很真",
    ],
    "bridge": [
        "也许{img1}会改变，{img2}仍会留下",
        "当{img1}散去，{img2}还在心里",
    ],
    "outro": [
        "{img1}远了，{img2}还在\n{hook}",
    ],
}


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.is_file():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {}


def _slot_seed(*parts: str) -> int:
    blob = "|".join(parts)
    return int(hashlib.sha256(blob.encode("utf-8")).hexdigest()[:8], 16)


def _pick(seq: list[str], slot: int) -> str:
    return seq[slot % len(seq)] if seq else ""


def _unique_title(g: GenreSpec, slot: int, *, used: set[str]) -> str:
    for offset in range(len(g.title_themes) * 3):
        base = _pick(list(g.title_themes), slot + offset)
        suffix_pool = ("", "之后", "里", "中", "时", "的路", "的夜")
        title = base + _pick(list(suffix_pool), slot + offset)
        if title not in used:
            used.add(title)
            return title
    title = f"{g.title_themes[0]}·{slot % 100}"
    used.add(title)
    return title


def _build_lyrics(g: GenreSpec, title: str, slot: int) -> str:
    r = random.Random(slot)
    imgs = list(g.lyric_imagery)
    r.shuffle(imgs)
    hook = _pick(list(_HOOKS), slot)
    lines: list[str] = []

    def fill(template: str) -> str:
        a = imgs[slot % len(imgs)]
        b = imgs[(slot + 3) % len(imgs)]
        return template.format(img1=a, img2=b, hook=hook)

    lines.append(f"[Verse 1]")
    lines.append(fill(_pick(_IMAGERY_LINES["verse"], slot)))
    lines.append(fill(_pick(_IMAGERY_LINES["verse"], slot + 1)))
    lines.append("")
    lines.append("[Pre-Chorus]")
    lines.append(fill(_pick(_IMAGERY_LINES["pre_chorus"], slot)))
    lines.append("")
    lines.append("[Chorus]")
    for ln in fill(_pick(_IMAGERY_LINES["chorus"], slot)).split("\n"):
        lines.append(ln)
    lines.append("")
    lines.append("[Verse 2]")
    lines.append(fill(_pick(_IMAGERY_LINES["verse"], slot + 2)))
    lines.append(fill(_pick(_IMAGERY_LINES["verse"], slot + 5)))
    lines.append("")
    lines.append("[Bridge]")
    lines.append(fill(_pick(_IMAGERY_LINES["bridge"], slot)))
    lines.append("")
    lines.append("[Chorus]")
    for ln in fill(_pick(_IMAGERY_LINES["chorus"], slot + 1)).split("\n"):
        lines.append(ln)
    lines.append("")
    lines.append("[Outro]")
    for ln in fill(_pick(_IMAGERY_LINES["outro"], slot)).split("\n"):
        lines.append(ln)
    return "\n".join(lines)


def _build_description(g: GenreSpec, title: str, artist: str) -> str:
    cfg = load_config()
    brand = cfg.get("brand") or "StateVerge Music V2"
    tagline = cfg.get("tagline") or "温柔 · 真实 · 克制"
    return (
        f"{title}\n\n"
        f"{g.label_zh}系中文原创歌曲 · {g.visual_style_zh}\n\n"
        f"演唱：{artist}\n"
        f"风格：{g.label_zh} / 华语抒情\n\n"
        f"{tagline}\n\n"
        f"订阅 {brand}，获取更多治愈与陪伴音乐。\n\n"
        f"#StateVerge #StateVergeMusic #华语音乐 #{g.label_zh}"
    ).strip()


def _build_suno_prompt(g: GenreSpec, title: str, artist: str, slot: int) -> str:
    bpm = g.bpm_range[0] + (slot % (g.bpm_range[1] - g.bpm_range[0] + 1))
    voice = "warm female Mandarin vocal" if "Fiona" in artist else "warm male Mandarin vocal"
    return (
        f"{voice}, {artist} signature Chinese ballad, "
        f"{g.suno_mood}, {g.suno_instruments}, {bpm} BPM, "
        f"cinematic restrained production, memorable chorus hook, "
        f"natural fluent Mandarin lyrics, no political content, no aggressive tone, "
        f"unique melody and lyrics for this song only, title: {title}, "
        f"imagery: {', '.join(g.lyric_imagery[:4])}, "
        f"avoid repetitive hooks across catalog, avoid cheap rhyme"
    )


def _thumbnail_text(title: str, g: GenreSpec) -> str:
    short = title if len(title) <= 12 else title[:11] + "…"
    return f"{short}\n{g.label_zh}"


def _hashtags(g: GenreSpec) -> list[str]:
    base = ["StateVerge", "StateVergeMusic", "华语音乐", "中文MV", g.label_zh]
    for em in g.emotions[:3]:
        if em not in base:
            base.append(em)
    return base


def _safety_check(text: str) -> None:
    forbidden = ("自杀", "自残", "仇恨", "色情", "暴力袭击", "政治口号")
    low = text.lower()
    for w in forbidden:
        if w in text or w in low:
            raise ValueError(f"content safety blocked: {w}")


def generate_song_package(
    *,
    genre: str | None = None,
    artist: str | None = None,
    slot: int | None = None,
    track_id: str = "",
    duration_hint_sec: float = 240.0,
) -> dict[str, Any]:
    """Generate full V2 output structure for one song."""
    cfg = load_config()
    artists = cfg.get("artists") or {"fiona_sv": "Fiona-SV", "james_sv": "James-SV"}

    r = random.Random()
    gid = (genre or r.choice(list(GENRE_IDS))).strip().lower()
    g = get_genre(gid)

    artist_key = (artist or cfg.get("default_artist") or "fiona_sv").strip().lower()
    if artist_key not in artists:
        artist_key = "fiona_sv"
    artist_name = str(artists[artist_key])

    tid = track_id or f"{gid}_{artist_key}_{random.randint(10000, 99999)}"
    s = slot if slot is not None else _slot_seed(tid, gid, artist_key)

    used_titles: set[str] = set()
    title = _unique_title(g, s, used=used_titles)
    lyrics = _build_lyrics(g, title, s)
    quotes = pick_quotes(gid, count=15, seed=s)

    _safety_check(lyrics)
    for q in quotes:
        _safety_check(q)

    pkg = {
        "title": title,
        "description": _build_description(g, title, artist_name),
        "genre": gid,
        "genre_label_zh": g.label_zh,
        "artist": artist_name,
        "artist_key": artist_key,
        "suno_prompt": _build_suno_prompt(g, title, artist_name, s),
        "lyrics": lyrics,
        "quotes": quotes,
        "visual_style": g.visual_style_zh,
        "visual_tags": list(g.visual_tags),
        "thumbnail_text": _thumbnail_text(title, g),
        "hashtags": _hashtags(g),
        "emotion": list(g.emotions),
        "track_id": tid,
        "slot": s,
        "duration_hint_sec": duration_hint_sec,
    }
    return pkg


def generate_batch(
    *,
    count: int = 10,
    genre: str | None = None,
    artist: str | None = None,
    seed: int = 42,
) -> list[dict[str, Any]]:
    r = random.Random(seed)
    used_titles: set[str] = set()
    out: list[dict[str, Any]] = []
    for i in range(max(1, count)):
        gid = genre or r.choice(list(GENRE_IDS))
        pkg = generate_song_package(genre=gid, artist=artist, slot=seed + i * 17, track_id=f"batch_{seed}_{i:03d}")
        # enforce title uniqueness in batch
        while pkg["title"] in used_titles:
            pkg = generate_song_package(genre=gid, artist=artist, slot=seed + i * 17 + len(used_titles), track_id=f"batch_{seed}_{i:03d}")
        used_titles.add(pkg["title"])
        out.append(pkg)
    return out
