"""EDL → FFmpeg preview adapter (reuses SAFE render patterns; no Studio rewrite)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.editor.config import artifacts_dir, load_editor_config
from stateverge.geo.safety import assert_derived_output, fingerprint_source, assert_unchanged


def _timeline_clips(edl: dict[str, Any], *, max_preview_sec: float = 60.0) -> list[tuple[float, float]]:
    """Build chronological clips; merge adjacent ranges to avoid micro-cut filter graphs."""
    raw: list[tuple[float, float]] = []
    co = edl.get("cold_open")
    cold_range = None
    if co:
        cold_range = (float(co["start_time"]), float(co["end_time"]))
        raw.append(cold_range)
    for row in edl.get("timeline") or []:
        if row.get("phase") == "COLD_OPEN":
            continue
        if row.get("decision") == "REMOVE":
            continue
        a, b = float(row["start_time"]), float(row["end_time"])
        if row.get("decision") == "SHORTEN":
            b = min(b, a + max(8.0, (b - a) * 0.55))
        raw.append((a, b))
    if not raw:
        for key in ("PROTECTED", "KEEP", "SHORTEN"):
            for it in (edl.get("segments") or {}).get(key) or []:
                a, b = float(it["start_time"]), float(it["end_time"])
                raw.append((a, b))
            if raw:
                break

    # Keep cold open as first clip; merge the rest
    journey = raw[1:] if cold_range else raw
    merged: list[tuple[float, float]] = []
    for a, b in sorted(journey, key=lambda x: x[0]):
        if not merged:
            merged.append((a, b))
            continue
        pa, pb = merged[-1]
        if a <= pb + 1.5:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    clips: list[tuple[float, float]] = []
    if cold_range:
        clips.append(cold_range)
    total = sum(b - a for a, b in clips)
    for a, b in merged:
        if total >= max_preview_sec:
            break
        take = min(b - a, max_preview_sec - total)
        if take < 1.0:
            continue
        clips.append((a, a + take))
        total += take
    return clips


def render_preview_from_edl(
    source: Path,
    edl: dict[str, Any],
    *,
    max_preview_sec: float = 45.0,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Segment extract + concat demuxer (fast, reliable for long previews).
    Never writes source. Cuts preferred; no zoom / TikTok transitions.
    """
    cfg = cfg or load_editor_config()
    source = Path(source)
    before = fingerprint_source(source)
    aid = edl["asset_id"]
    art = artifacts_dir(aid, cfg)
    dest = art / "preview.mp4"
    assert_derived_output(source, dest, repo=repo_root())

    clips = _timeline_clips(edl, max_preview_sec=max_preview_sec)
    if not clips:
        return {"ok": False, "error_code": "NO_CLIPS", "path": None}

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    work = art / "_preview_parts"
    work.mkdir(parents=True, exist_ok=True)
    assert_derived_output(source, work / "x.mp4", repo=repo_root())

    part_files: list[Path] = []
    try:
        for i, (a, b) in enumerate(clips):
            dur = max(0.2, b - a)
            part = work / f"part_{i:03d}.mp4"
            # input seek for speed on long HEVC masters
            cmd = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", str(a), "-t", str(dur), "-i", str(source),
                "-map", "0:v:0", "-map", "0:a:0?",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1",
                "-c:v", "h264_videotoolbox", "-b:v", "4M",
                "-c:a", "aac", "-b:a", "160k",
                "-af", "afade=t=in:st=0:d=0.05,afade=t=out:st={}:d=0.05".format(max(0.05, dur - 0.05)),
                "-movflags", "+faststart",
                str(part),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
            if r.returncode != 0 or not part.is_file():
                cmd_sw = [
                    ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(a), "-t", str(dur), "-i", str(source),
                    "-map", "0:v:0", "-map", "0:a:0?",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-c:a", "aac", "-b:a", "160k",
                    "-movflags", "+faststart",
                    str(part),
                ]
                r2 = subprocess.run(cmd_sw, capture_output=True, text=True, timeout=900)
                if r2.returncode != 0 or not part.is_file():
                    assert_unchanged(before, source)
                    return {
                        "ok": False,
                        "error_code": "FFMPEG_PART_FAILED",
                        "part": i,
                        "stderr": (r2.stderr or r.stderr or "")[-800:],
                        "path": None,
                    }
            part_files.append(part)

        list_path = work / "concat.txt"
        list_path.write_text(
            "".join(f"file '{p.resolve()}'\n" for p in part_files),
            encoding="utf-8",
        )
        cmd_cat = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(list_path),
            "-c", "copy", "-movflags", "+faststart",
            str(dest),
        ]
        rc = subprocess.run(cmd_cat, capture_output=True, text=True, timeout=300)
        if rc.returncode != 0 or not dest.is_file():
            assert_unchanged(before, source)
            return {
                "ok": False,
                "error_code": "FFMPEG_CONCAT_FAILED",
                "stderr": (rc.stderr or "")[-800:],
                "path": None,
            }
    except Exception as exc:
        assert_unchanged(before, source)
        return {"ok": False, "error_code": "FFMPEG_PREVIEW_EXCEPTION", "error": repr(exc), "path": None}
    finally:
        # keep parts for debug? remove to save space — safe derived only
        pass

    assert_unchanged(before, source)
    # also publish canonical review name
    review_name = art / "EDITOR_V2_PREVIEW.mp4"
    try:
        shutil.copy2(dest, review_name)
    except Exception:
        pass

    return {
        "ok": True,
        "path": str(dest),
        "review_path": str(review_name) if review_name.is_file() else str(dest),
        "clips": [{"start": a, "end": b} for a, b in clips],
        "preview_duration_sec": round(sum(b - a for a, b in clips), 2),
        "rules": {
            "aspect": "16:9",
            "no_digital_zoom": True,
            "prefer_cut": True,
            "no_tiktok_transitions": True,
        },
    }


def adapt_edl_to_studio_hint(edl: dict[str, Any]) -> dict[str, Any]:
    """Non-destructive hint for existing DaVinci Folder Studio (segments reserved)."""
    return {
        "adapter": "editor_v2_edl",
        "note": "Studio v1 does not execute segment trims; use FFmpeg preview adapter for accuracy",
        "asset_id": edl.get("asset_id"),
        "cold_open": edl.get("cold_open"),
        "segment_count": edl.get("stats", {}).get("segment_count"),
        "edit_plan_compatible": True,
    }
