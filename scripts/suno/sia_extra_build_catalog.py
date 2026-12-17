#!/usr/bin/env python3
"""Build the album catalog for the Sia *extra-lane* MV pipeline.

For each staged track under the extra-lane audio dir:
  1. ASR-transcribe (faster-whisper small, en) to get the lyrics text.
  2. Ask OpenAI (gpt-4o-mini, raw REST) for a short evocative English song title.
  3. Emit one album object per folder (category == folder name) with two
     prompt_variants whose ``title`` is ``"<Album> — <SongTitle>"`` so the
     pipeline's resolve_song_title() shows <SongTitle>.

Writes:
  - config/stateverge_vocal_albums_sia_extra.json   (the lane's album_catalog_json)
  - data/music_library/sia_extra/transcripts/<track>.txt  (reference lyrics)

Run:
  .venv_audio/bin/python3 scripts/suno/sia_extra_build_catalog.py
(needs OPENAI_API_KEY in env; network access)
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

AUDIO_ROOT = Path("/Volumes/SV_BACKUP/suno/stateverge_sia_extra")
REPO = Path(__file__).resolve().parents[2]
CATALOG_OUT = REPO / "config" / "stateverge_vocal_albums_sia_extra.json"
TRANSCRIPT_DIR = REPO / "data" / "music_library" / "sia_extra" / "transcripts"

# Pretty album labels per style suffix (after the artist token).
STYLE_LABELS = {
    "sia_core_burst": "Core Burst",
    "sia_restrained_release": "Restrained Release",
    "sia_dark_gospel": "Dark Gospel",
    "sia_ambient_anthem": "Ambient Anthem",
}


def album_label(folder: str) -> str:
    for suffix, label in STYLE_LABELS.items():
        if folder.endswith(suffix):
            return label
    return folder.replace("_", " ").title()


def transcribe(audio: Path) -> str:
    from faster_whisper import WhisperModel  # type: ignore

    global _MODEL
    try:
        _MODEL
    except NameError:
        _MODEL = WhisperModel("small", device="auto", compute_type="auto")
    segments, _ = _MODEL.transcribe(str(audio), language="en", vad_filter=True)
    return " ".join(s.text.strip() for s in segments).strip()


SYSTEM = (
    "You are a music A&R who names songs. Given a song's transcribed lyrics and a "
    "style brief, return STRICT JSON {\"title\": \"...\"}. The title must be an "
    "evocative English song title, 2 to 5 words, Title Case, no surrounding quotes, "
    "no punctuation, drawn from the emotional hook of the lyrics. If lyrics are "
    "empty or unintelligible, invent a fitting title from the style brief."
)


def openai_title(lyrics: str, style: str) -> str | None:
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        return None
    user = json.dumps({"style": style, "lyrics": lyrics[:1500]}, ensure_ascii=False)
    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        "temperature": 0.8,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="replace"))
        txt = (((raw.get("choices") or [{}])[0] or {}).get("message") or {}).get("content") or ""
        title = (json.loads(txt).get("title") or "").strip()
        title = re.sub(r'[\"\u201c\u201d]', "", title).strip(" .-")
        return title or None
    except Exception as exc:  # noqa: BLE001
        print(f"    openai title error: {exc}", file=sys.stderr)
        return None


def main() -> None:
    TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)
    folders = sorted(
        p for p in AUDIO_ROOT.iterdir() if p.is_dir() and not p.name.startswith(".")
    )
    albums: list[dict] = []
    for folder in folders:
        tracks = sorted(
            f for f in folder.glob("*.mp3") if not f.name.startswith("._")
        )
        if not tracks:
            continue
        label = album_label(folder.name)
        style = label
        variants = []
        for tr in tracks:
            print(f"[asr] {tr.name} …", flush=True)
            lyrics = transcribe(tr)
            (TRANSCRIPT_DIR / f"{tr.stem}.txt").write_text(lyrics, encoding="utf-8")
            title = openai_title(lyrics, style) or label
            print(f"      → title: {title}", flush=True)
            variants.append(
                {
                    "title": f"{label} — {title}",
                    "song_title": title,
                    "lyrics": lyrics,
                    "audio_file": tr.name,
                }
            )
        albums.append(
            {
                "category": folder.name,
                "title": label,
                "n_songs": len(variants),
                "prompt_variants": variants,
            }
        )
    CATALOG_OUT.write_text(
        json.dumps(albums, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"\n✅ wrote {CATALOG_OUT}  ({len(albums)} albums, "
          f"{sum(len(a['prompt_variants']) for a in albums)} tracks)")
    for a in albums:
        for v in a["prompt_variants"]:
            print(f"   {a['category']}/{v['audio_file']}  →  {v['song_title']}")


if __name__ == "__main__":
    main()
