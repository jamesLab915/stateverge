"""Anti-duplication registry and similarity checks."""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = _REPO / "config" / "stateverge_music_v3_zh.json"


def _load_cfg() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def registry_path() -> Path:
    cfg = _load_cfg()
    return Path(str(cfg.get("registry_json") or "/Volumes/SV_CACHE/stateverge_music_v3_zh_cache/registry.json"))


def _norm(text: str) -> str:
    text = re.sub(r"\s+", "", (text or "").strip().lower())
    return re.sub(r"[^\w\u4e00-\u9fff]", "", text)


def _prompt_key(prompt: str) -> str:
    text = str(prompt or "")
    m = re.search(r"story id\s*([^\s,]+)", text, flags=re.IGNORECASE)
    if m:
        return _norm(m.group(1))
    parts: list[str] = []
    for pat in (
        r"theme:\s*([^,]+)",
        r"scene:\s*([^,]+)",
        r"emotion:\s*([^,]+)",
    ):
        m2 = re.search(pat, text, flags=re.IGNORECASE)
        if m2:
            parts.append(m2.group(1).strip())
    if parts:
        return _norm("|".join(parts))
    return _norm(text[-160:])


def similarity(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    return SequenceMatcher(None, na, nb).ratio()


def _lyrics_signature(lyrics: str) -> str:
    lines = [ln.strip() for ln in lyrics.splitlines() if ln.strip() and not ln.startswith("[")]
    if not lines:
        return _norm(lyrics)
    core: list[str] = [lines[0]]
    if len(lines) > 1:
        core.append(lines[1])
    for ln in lines:
        if ln.startswith("《") or "把故事写进歌里" in ln or "名叫《" in ln:
            core.append(ln)
    for ln in lines:
        if "[Chorus]" in ln:
            continue
        if len(ln) >= 10 and ln not in core:
            core.append(ln)
        if len(core) >= 10:
            break
    return _norm("".join(core))


def quote_overlap(a: list[str] | tuple[str, ...], b: list[str] | tuple[str, ...]) -> float:
    sa = {str(x).strip() for x in (a or []) if str(x).strip()}
    sb = {str(x).strip() for x in (b or []) if str(x).strip()}
    if not sa or not sb:
        return 0.0
    shared = len(sa & sb)
    return shared / min(len(sa), len(sb))


def load_registry() -> list[dict[str, Any]]:
    p = registry_path()
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return list(data.get("entries") or [])
    except (json.JSONDecodeError, OSError):
        return []


def save_registry(entries: list[dict[str, Any]]) -> None:
    p = registry_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps({"version": "v3", "count": len(entries), "entries": entries}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def is_duplicate(
    pkg: dict[str, Any],
    *,
    entries: list[dict[str, Any]] | None = None,
    thresholds: dict[str, float] | None = None,
) -> tuple[bool, str]:
    cfg = _load_cfg()
    th = thresholds or cfg.get("dedup_thresholds") or {}
    rows = entries if entries is not None else load_registry()

    title = str(pkg.get("title") or "")
    lyrics = str(pkg.get("lyrics") or "")
    prompt = str(pkg.get("suno_prompt") or "")
    quotes = list(pkg.get("quotes") or [])

    for row in rows:
        nt, ot = _norm(title), _norm(str(row.get("title") or ""))
        if nt and ot and nt == ot:
            return True, f"title_duplicate:{row.get('title')}"
        if similarity(_lyrics_signature(lyrics), _lyrics_signature(str(row.get("lyrics") or ""))) >= float(th.get("lyrics") or 0.6):
            return True, "lyrics_similar"
        row_prompt = str(row.get("suno_prompt") or "")
        pk = _prompt_key(prompt)
        rk = _prompt_key(row_prompt)
        if pk and rk and pk == rk:
            return True, "prompt_similar"
        if quotes and row.get("quotes") and quote_overlap(quotes, row.get("quotes") or []) >= float(th.get("quotes") or 0.5):
            return True, "quotes_similar"
    return False, ""


def register_package(pkg: dict[str, Any], *, entries: list[dict[str, Any]] | None = None) -> None:
    rows = list(entries if entries is not None else load_registry())
    rows.append({
        "track_id": pkg.get("track_id"),
        "title": pkg.get("title"),
        "genre": pkg.get("genre"),
        "scene": pkg.get("scene"),
        "lyrics": pkg.get("lyrics"),
        "suno_prompt": pkg.get("suno_prompt"),
        "quotes": pkg.get("quotes"),
        "thumbnail_text": pkg.get("thumbnail_text"),
        "differentiation_axes": pkg.get("differentiation_axes") or {},
    })
    save_registry(rows)
