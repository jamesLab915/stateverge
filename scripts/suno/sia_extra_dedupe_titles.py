#!/usr/bin/env python3
"""Make all song titles in the Sia extra-lane catalog unique.

For every duplicate song_title (keeping the first occurrence), ask OpenAI for a
fresh, distinct title using the saved transcript and the set of already-used
titles as an exclusion list. Rewrites the catalog in place.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CATALOG = REPO / "config" / "stateverge_vocal_albums_sia_extra.json"
TRANSCRIPT_DIR = REPO / "data" / "music_library" / "sia_extra" / "transcripts"

SYSTEM = (
    "You are a music A&R who names songs. Return STRICT JSON {\"title\": \"...\"}. "
    "Give an evocative English song title, 2 to 5 words, Title Case, no quotes, no "
    "punctuation, drawn from the lyrics' emotional hook. It MUST be clearly different "
    "from every title in the provided 'avoid' list."
)


def ask(lyrics: str, avoid: list[str]) -> str | None:
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        return None
    user = json.dumps({"avoid": avoid, "lyrics": lyrics[:1500]}, ensure_ascii=False)
    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
        "temperature": 1.0,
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
        t = (json.loads(txt).get("title") or "").strip()
        return re.sub(r'[\"\u201c\u201d]', "", t).strip(" .-") or None
    except Exception as exc:  # noqa: BLE001
        print(f"  error: {exc}", file=sys.stderr)
        return None


def main() -> None:
    albums = json.loads(CATALOG.read_text(encoding="utf-8"))
    used: set[str] = set()
    changed = 0
    for a in albums:
        for v in a["prompt_variants"]:
            title = v["song_title"]
            if title.lower() not in used:
                used.add(title.lower())
                continue
            # duplicate → regenerate
            stem = Path(v["audio_file"]).stem
            lyrics = ""
            tf = TRANSCRIPT_DIR / f"{stem}.txt"
            if tf.is_file():
                lyrics = tf.read_text(encoding="utf-8")
            new = None
            for _ in range(4):
                cand = ask(lyrics, sorted({*used}))
                if cand and cand.lower() not in used:
                    new = cand
                    break
            if not new:
                # last resort: suffix
                base = title
                i = 2
                while f"{base} {i}".lower() in used:
                    i += 1
                new = f"{base} {i}"
            print(f"  {stem}: '{title}' -> '{new}'")
            v["song_title"] = new
            v["title"] = f"{a['title']} — {new}"
            used.add(new.lower())
            changed += 1
    CATALOG.write_text(json.dumps(albums, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n✅ dedupe done, {changed} titles changed")
    for a in albums:
        for v in a["prompt_variants"]:
            print(f"   {v['audio_file']}  →  {v['song_title']}")


if __name__ == "__main__":
    main()
