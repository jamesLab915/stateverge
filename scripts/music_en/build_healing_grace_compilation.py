#!/usr/bin/env python3
"""Build Week 1 flagship: Healing Grace · 45 Minutes of Quiet Songs for Rest."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.music_video_renderer import concat_music_with_crossfade, probe_duration  # noqa: E402

CONFIG_PATH = REPO / "config" / "stateverge_music_en_week1_compilation_v1.json"
ALBUMS = REPO / "data" / "music_library" / "en_v2" / "albums_en.json"
FFMPEG = "ffmpeg"


def _resolve_tracks(cfg: dict, albums: dict) -> list[dict]:
    by_cat: dict[str, list[dict]] = {}
    for a in albums.get("albums") or []:
        by_cat[str(a["category"])] = list(a.get("tracks") or [])
    resolved = []
    for spec in cfg.get("tracks") or []:
        cat = str(spec["category"])
        idx = int(spec["index"])
        pool = by_cat.get(cat) or []
        track = next((t for t in pool if int(t.get("index") or 0) == idx), None)
        if not track:
            raise SystemExit(f"Missing track {cat} #{idx}")
        resolved.append({**spec, **track})
    return resolved


def _build_description(tracks: list[dict], channel_url: str) -> str:
    lines = [
        "For the moments when even rest feels heavy.",
        "",
        "45 minutes of quiet original songs from StateVerge Music —",
        "faith-touched companion music for people walking through heavy seasons.",
        "Sung by James-SV and Fiona-SV.",
        "Filmed across the real streets of New York at night.",
        "",
        "This is not lofi. This is not worship music.",
        "This is music to sit with you when nothing else fits.",
        "",
        "For: rest · sleep · grief · burnout · long quiet evenings",
        "",
        "🎧 Tracklist",
    ]
    t = 0
    for tr in tracks:
        m, s = divmod(t, 60)
        lines.append(f'{m:02d}:{s:02d} — "{tr["title"]}" · {tr.get("voice") or tr.get("assigned_vocal", "")}')
        ap = Path(str(tr["audio_path"]))
        t += int(probe_duration(ap))
    lines.extend(
        [
            "",
            "─────────────────",
            "About StateVerge Music",
            "We make quiet songs for heavy seasons.",
            "James-SV (baritone) and Fiona-SV (soprano) are our two voices.",
            "Every song is original. Every image is real New York.",
            "─────────────────",
            "",
            f"🌃 More from StateVerge Music → {channel_url}",
            "",
            "#PeacefulMusic #SleepMusic #RestMusic #HealingMusic #QuietSongs "
            "#StateVergeMusic #JamesSV #FionaSV #FaithMusic #OriginalMusic #NYCMusic",
        ]
    )
    return "\n".join(lines)


def _pick_footage(dirs: list[str], *, keywords: tuple[str, ...], limit: int = 12) -> list[Path]:
    found: list[Path] = []
    for d in dirs:
        root = Path(d).expanduser()
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*.mp4")):
            if p.name.startswith("._"):
                continue
            low = str(p).lower()
            if any(k in low for k in keywords):
                found.append(p.resolve())
            elif not keywords:
                found.append(p.resolve())
            if len(found) >= limit:
                return found
    if not found:
        for d in dirs:
            root = Path(d).expanduser()
            if not root.is_dir():
                continue
            for p in sorted(root.rglob("*.mp4")):
                if not p.name.startswith("._"):
                    found.append(p.resolve())
                if len(found) >= limit:
                    return found
    return found


def _loop_video_to_duration(clips: list[Path], duration: float, out: Path) -> None:
    if not clips:
        raise SystemExit("No footage clips found")
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        parts: list[Path] = []
        filled = 0.0
        i = 0
        while filled < duration + 1 and i < 500:
            src = clips[i % len(clips)]
            dur = min(probe_duration(src), max(30.0, duration - filled))
            if dur <= 0:
                i += 1
                continue
            part = tdir / f"seg_{i:04d}.mp4"
            subprocess.run(
                [
                    FFMPEG,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(src),
                    "-t",
                    f"{dur:.3f}",
                    "-an",
                    "-vf",
                    "scale=1920:1080:force_original_aspect_ratio=decrease,"
                    "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "20",
                    str(part),
                ],
                check=True,
            )
            parts.append(part)
            filled += dur
            i += 1
        list_f = tdir / "concat.txt"
        list_f.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        vid_only = tdir / "video.mp4"
        subprocess.run(
            [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(list_f), "-c", "copy", str(vid_only)],
            check=True,
        )
        subprocess.run(
            [
                FFMPEG,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(vid_only),
                "-t",
                f"{duration:.3f}",
                "-c",
                "copy",
                str(out),
            ],
            check=True,
        )


def _mux_av(video: Path, audio: Path, out: Path) -> None:
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video),
            "-i",
            str(audio),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    albums = json.loads(ALBUMS.read_text(encoding="utf-8"))
    tracks = _resolve_tracks(cfg, albums)
    audio_paths = [Path(t["audio_path"]) for t in tracks]
    out_dir = Path(str(cfg.get("output_dir") or "")).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    base = str(cfg.get("output_basename") or "healing_grace_45m")
    work = out_dir / f".{base}_work"
    work.mkdir(parents=True, exist_ok=True)

    cf = float(cfg.get("crossfade_sec") or 2.0)
    target = float(cfg.get("target_duration_sec") or 2700)
    mixed_audio, audio_dur = concat_music_with_crossfade(
        audio_paths, work / f"{base}_audio.m4a", crossfade_sec=cf, target_duration=target
    )
    print(f"Audio mix: {audio_dur:.1f}s → {mixed_audio}")

    search_dirs = [str(x) for x in (cfg.get("footage_search_dirs") or [])]
    clips = _pick_footage(search_dirs, keywords=("hoboken", "manhattan", "night", "hudson", "skyline"))
    print(f"Footage clips: {len(clips)}")
    video_only = work / f"{base}_video.mp4"
    _loop_video_to_duration(clips, audio_dur, video_only)

    final = out_dir / f"{base}_final.mp4"
    _mux_av(video_only, mixed_audio, final)
    print(f"Final: {final} ({probe_duration(final):.1f}s)")

    channel_url = "https://www.youtube.com/channel/UCmnxvL9-ei3jM2Br3wBhuUQ"
    desc = _build_description(tracks, channel_url)
    desc_path = REPO / "data/youtube_music_en_playlists" / "healing_grace_45m_description.txt"
    desc_path.parent.mkdir(parents=True, exist_ok=True)
    desc_path.write_text(desc + "\n", encoding="utf-8")
    meta = {
        "title": cfg.get("youtube_title"),
        "description_path": str(desc_path),
        "pinned_comment": cfg.get("pinned_comment"),
        "tags": "SleepMusic,RestMusic,PeacefulMusic,HealingMusic,QuietSongs,StateVergeMusic,JamesSV,FionaSV,FaithMusic,OriginalMusic,NYCMusic",
        "final_video": str(final),
        "track_count": len(tracks),
        "duration_sec": probe_duration(final),
    }
    meta_path = out_dir / f"{base}_upload_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Upload meta → {meta_path}")
    print(f"Description → {desc_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
