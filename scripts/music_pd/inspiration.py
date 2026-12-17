"""Public Domain Classic MV — center inspiration + opening title card (same layout as 国语)."""
from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from stateverge_music.artist import resolve_content_package, resolve_song_title
from stateverge_music.config import load_config


def build_inspiration(
    audio_path: Path,
    *,
    video_duration: float,
    artist_id: str,
    song_title: str = "",
    lyrics_text: str = "",
    album_folder: str = "",
    track_file: str = "",
    refresh: bool = False,
    log: list[str] | None = None,
) -> tuple[dict[str, Any] | None, list[Any]]:
    _ = artist_id, lyrics_text, refresh
    log = log or []
    cfg = load_config()
    if not cfg.get("inspiration_enabled"):
        log.append("inspiration_disabled")
        return None, []

    album = album_folder or audio_path.parent.name
    track = track_file or audio_path.name
    pkg = resolve_content_package(album, track)
    quotes: list[str] = []
    if pkg:
        quotes = [str(x).strip() for x in (pkg.get("quotes") or []) if str(x).strip()]

    repo = Path(str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge"))
    import sys

    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    if not quotes:
        from agents.music_pd_classic.quotes import pick_quotes

        seed = hash(f"{audio_path}|{song_title}") % (2**31)
        quotes = pick_quotes(count=22, seed=seed)

    from agents.encouragement_subtitles import SubtitleCue

    title = song_title.strip() or resolve_song_title(album, track)[0]
    opening_text = quotes[0] if quotes else ""

    hold = float(cfg.get("inspiration_hold_seconds") or 5.0)
    skip_start = float(cfg.get("title_card_seconds") or 10) + 2.0
    skip_end = 8.0
    rng = random.Random(hash(str(audio_path)) % (2**31))
    cues: list[Any] = []
    t = skip_start
    body_quotes = quotes[1:] if len(quotes) > 1 else quotes
    for q in body_quotes:
        if t >= video_duration - skip_end:
            break
        end = min(t + hold, video_duration - skip_end)
        if end > t + 0.2:
            cues.append(SubtitleCue(start=t, end=end, text=q))
        t += rng.uniform(20.0, 30.0)

    payload = {
        "source": "pd_classic_quotes",
        "count": len(cues),
        "opening_text": opening_text,
        "song_title": title,
    }
    log.append(f"inspiration_cues={len(cues)} opening_en={bool(opening_text)} source=pd_classic_quotes")
    return payload, cues
