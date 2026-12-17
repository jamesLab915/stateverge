"""Gather every downloaded XHS note's audio into one MP3 library, named by title.

Reads each note folder's audio.m4a (falls back to video_*.mp4) + _meta.json, then
transcodes to MP3 (320k) into a per-creator subfolder, filename = sanitized title.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOTS = [
    Path("/Volumes/SV_CACHE/deliverables/xhs_muse_music"),
    Path("/Volumes/SV_CACHE/deliverables/xhs_sound_rest"),
]
DEST = Path("/Volumes/SV_CACHE/deliverables/xhs_audio_mp3")

_BAD = re.compile(r'[\\/:*?"<>|\n\r\t]+')


def safe_name(s: str, fallback: str) -> str:
    s = _BAD.sub(" ", s or "").strip().strip(".")
    s = re.sub(r"\s+", " ", s)
    s = s[:120].strip()
    return s or fallback


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    total = ok = fail = 0
    for root in ROOTS:
        if not root.is_dir():
            continue
        for note_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")):
            src = note_dir / "audio.m4a"
            if not src.is_file():
                vids = list(note_dir.glob("video_*.mp4"))
                if not vids:
                    continue
                src = vids[0]
            meta_f = note_dir / "_meta.json"
            title = author = ""
            if meta_f.is_file():
                try:
                    m = json.loads(meta_f.read_text(encoding="utf-8"))
                    title = m.get("title") or ""
                    author = m.get("author") or ""
                except Exception:  # noqa: BLE001
                    pass
            creator = safe_name(author, root.name)
            out_dir = DEST / creator
            out_dir.mkdir(parents=True, exist_ok=True)
            base = safe_name(title, note_dir.name)
            out = out_dir / f"{base}.mp3"
            if out.exists():  # collision -> disambiguate with short note id
                out = out_dir / f"{base}_{note_dir.name[:8]}.mp3"

            total += 1
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
                   "-vn", "-c:a", "libmp3lame", "-b:a", "320k", str(out)]
            r = subprocess.run(cmd, stdin=subprocess.DEVNULL)
            if r.returncode == 0 and out.is_file():
                ok += 1
                print(f"  OK  [{creator}] {out.name}", flush=True)
            else:
                fail += 1
                print(f"  FAIL {note_dir.name} -> {out.name}", flush=True)
    print(f"MP3_EXPORT_DONE total={total} ok={ok} fail={fail} dest={DEST}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
