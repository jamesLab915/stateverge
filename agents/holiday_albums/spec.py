"""Holiday-album spec: dataclasses, config loader, raw-prompt parser, song planner."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO / "config" / "stateverge_holiday_albums_v1.json"


def slugify(text: str) -> str:
    s = re.sub(r"[^\w\s-]", "", str(text).lower()).strip()
    s = re.sub(r"[\s_-]+", "_", s)
    return s.strip("_") or "untitled"


@dataclass
class Variant:
    """One sonic treatment of a holiday (e.g. 'Orchestral')."""

    holiday_key: str
    holiday_label: str
    variant_key: str
    name: str
    genre: str = ""
    intro: str = ""
    instrumentation: str = ""
    mood: str = ""
    tempo_bpm: int = 0
    time_sig: str = "4/4"
    voice: str = ""
    instrumental_only: bool = False
    key: str = ""
    structure: str = ""
    style_ref: str = ""
    thumbnail_title: str = ""
    thumbnail_subtitle: str = ""
    youtube_title: str = ""
    tags: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    image_keywords: list[str] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return f"{slugify(self.holiday_key)}_{self.variant_key.lower()}_{slugify(self.name)}"

    @property
    def display(self) -> str:
        return f"{self.holiday_label} \u2014 Variant {self.variant_key}: {self.name}"

    def to_dict(self) -> dict[str, Any]:
        d = self.__dict__.copy()
        d["slug"] = self.slug
        d["display"] = self.display
        return d


@dataclass
class SongPlan:
    target_duration_sec: int
    avg_song_sec: int
    unique_songs: int
    loop_to_target: bool
    estimated_unique_sec: int
    estimated_total_sec: int
    loops_needed: float

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class HolidayConfig:
    raw: dict[str, Any]
    path: Path

    @property
    def defaults(self) -> dict[str, Any]:
        return dict(self.raw.get("defaults") or {})

    @property
    def channel_name(self) -> str:
        return str(self.raw.get("channel_name") or "StateVerge Music")

    @property
    def channel_url(self) -> str:
        return str(self.raw.get("channel_url") or "")

    @property
    def youtube_channel_id(self) -> str:
        return str(self.raw.get("youtube_channel_id") or "")

    def holiday_keys(self) -> list[str]:
        return list((self.raw.get("holidays") or {}).keys())

    def variant_keys(self, holiday_key: str) -> list[str]:
        h = (self.raw.get("holidays") or {}).get(holiday_key) or {}
        return list((h.get("variants") or {}).keys())

    def get_variant(self, holiday_key: str, variant_key: str) -> Variant:
        holidays = self.raw.get("holidays") or {}
        if holiday_key not in holidays:
            raise KeyError(f"unknown holiday: {holiday_key!r} (have: {list(holidays)})")
        h = holidays[holiday_key]
        variants = h.get("variants") or {}
        vk = variant_key.upper()
        if vk not in variants:
            raise KeyError(f"unknown variant {vk!r} for {holiday_key} (have: {list(variants)})")
        v = variants[vk]
        return Variant(
            holiday_key=holiday_key,
            holiday_label=str(h.get("label") or holiday_key.title()),
            variant_key=vk,
            name=str(v.get("name") or vk),
            genre=str(v.get("genre") or ""),
            intro=str(v.get("intro") or ""),
            instrumentation=str(v.get("instrumentation") or ""),
            mood=str(v.get("mood") or ""),
            tempo_bpm=int(v.get("tempo_bpm") or 0),
            time_sig=str(v.get("time_sig") or "4/4"),
            voice=str(v.get("voice") or ""),
            instrumental_only=bool(v.get("instrumental_only")),
            key=str(v.get("key") or ""),
            structure=str(v.get("structure") or ""),
            style_ref=str(v.get("style_ref") or ""),
            thumbnail_title=str(v.get("thumbnail_title") or v.get("name") or ""),
            thumbnail_subtitle=str(v.get("thumbnail_subtitle") or ""),
            youtube_title=str(v.get("youtube_title") or ""),
            tags=list(v.get("tags") or []),
            exclude=list(v.get("exclude") or []),
            image_keywords=list(h.get("image_keywords") or []),
        )

    def all_variants(self, holiday_key: str | None = None) -> list[Variant]:
        keys = [holiday_key] if holiday_key else self.holiday_keys()
        out: list[Variant] = []
        for hk in keys:
            for vk in self.variant_keys(hk):
                out.append(self.get_variant(hk, vk))
        return out

    def plan_songs(self, *, overrides: dict[str, Any] | None = None) -> SongPlan:
        d = self.defaults
        o = overrides or {}
        target = int(o.get("target_duration_sec") or d.get("target_duration_sec") or 7200)
        avg = int(o.get("avg_song_sec") or d.get("avg_song_sec") or 210)
        unique = int(o.get("unique_songs") or d.get("unique_songs") or 0)
        loop = bool(d.get("loop_to_target", True) if "loop_to_target" not in o else o["loop_to_target"])
        if unique <= 0:
            unique = max(1, math.ceil(target / max(1, avg)))
        unique_sec = unique * avg
        if loop and unique_sec > 0:
            loops = max(1.0, target / unique_sec)
            total = max(target, unique_sec)
        else:
            loops = 1.0
            total = unique_sec
        return SongPlan(
            target_duration_sec=target,
            avg_song_sec=avg,
            unique_songs=unique,
            loop_to_target=loop,
            estimated_unique_sec=unique_sec,
            estimated_total_sec=int(total),
            loops_needed=round(loops, 2),
        )


def load_config(path: Path | str | None = None) -> HolidayConfig:
    p = Path(path) if path else DEFAULT_CONFIG_PATH
    raw = json.loads(p.read_text(encoding="utf-8"))
    return HolidayConfig(raw=raw, path=p)


# --- raw prompt parsing (so future holidays can be pasted verbatim) -----------

_FIELD_ALIASES = {
    "genre": "genre",
    "instrumentation": "instrumentation",
    "mood": "mood",
    "voice": "voice",
    "key": "key",
    "structure": "structure",
    "style ref": "style_ref",
    "style_ref": "style_ref",
    "thumbnail title": "thumbnail_title",
    "thumbnail subtitle": "thumbnail_subtitle",
    "youtube title": "youtube_title",
    "tags": "tags",
    "exclude": "exclude",
}

_HEADER_RE = re.compile(
    r"\[THEME\]\s*(?P<holiday>.+?)\s*\u2014\s*Variant\s*(?P<vk>[A-Z])\s*:\s*(?P<name>.+)",
    re.IGNORECASE,
)
_TEMPO_RE = re.compile(r"(?P<bpm>\d+)\s*BPM\s*\|\s*(?P<sig>\d+/\d+)", re.IGNORECASE)


def parse_prompt_block(text: str) -> dict[str, Any]:
    """Parse one ``[THEME] X — Variant Y: Name`` prompt block into variant fields.

    Tolerant of the loose key: value format the user pastes. Returns a dict
    shaped like a config ``variants[...]`` entry (plus ``holiday`` / ``variant_key``).
    """
    out: dict[str, Any] = {"tags": [], "exclude": []}
    lines = [ln.rstrip() for ln in str(text).strip().splitlines() if ln.strip()]
    for ln in lines:
        hm = _HEADER_RE.search(ln)
        if hm:
            out["holiday"] = hm.group("holiday").strip()
            out["variant_key"] = hm.group("vk").strip().upper()
            out["name"] = hm.group("name").strip()
            continue
        intro_m = re.match(r"\[Intro:\s*(?P<v>.+?)\]\s*$", ln)
        if intro_m:
            out["intro"] = intro_m.group("v").strip()
            continue
        if ":" not in ln:
            continue
        raw_key, _, val = ln.partition(":")
        key = raw_key.strip().lower()
        val = val.strip()
        if key == "tempo":
            tm = _TEMPO_RE.search(val)
            if tm:
                out["tempo_bpm"] = int(tm.group("bpm"))
                out["time_sig"] = tm.group("sig")
            continue
        field_name = _FIELD_ALIASES.get(key)
        if not field_name:
            continue
        if field_name in ("tags", "exclude"):
            out[field_name] = [t.strip() for t in re.split(r"[,\uff0c]", val) if t.strip()]
        else:
            out[field_name] = val
    if str(out.get("voice", "")).strip().upper().startswith("INSTRUMENTAL"):
        out["instrumental_only"] = True
    return out


def parse_prompt_blocks(text: str) -> list[dict[str, Any]]:
    """Split a paste containing multiple ``[THEME] ...`` blocks and parse each."""
    chunks = re.split(r"(?=\[THEME\])", str(text))
    return [parse_prompt_block(c) for c in chunks if "[THEME]" in c]
