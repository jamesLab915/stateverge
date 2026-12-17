"""Opening contact sheet — grab frames for top opening candidates."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.geo.safety import assert_derived_output, fingerprint_source, assert_unchanged


def _grab(source: Path, t: float, dest: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    assert_derived_output(source, dest, repo=repo_root())
    r = subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", str(max(0, t)), "-i", str(source),
            "-frames:v", "1", "-vf", "scale=480:-2",
            str(dest),
        ],
        capture_output=True, text=True, timeout=60,
    )
    return r.returncode == 0 and dest.is_file()


def write_opening_contact_sheet(
    source: Path,
    candidates: list[dict[str, Any]],
    *,
    out_path: Path,
    asset_id: str,
) -> dict[str, Any]:
    """Create a tiled JPG of top opening candidates (Pillow). Never mutates source."""
    before = fingerprint_source(source)
    cache = repo_root() / "data" / "editor_v2" / "cache" / "openings" / asset_id
    cache.mkdir(parents=True, exist_ok=True)
    frames: list[Path] = []
    labels: list[str] = []
    for i, c in enumerate(candidates[:5]):
        t = float(c.get("timestamp") or c.get("start_time") or 0)
        dest = cache / f"open_{i}_{int(t)}.jpg"
        if _grab(source, t + 0.5, dest):
            frames.append(dest)
            labels.append(
                f"#{i+1} {t:.0f}s score={c.get('score')} {str(c.get('reason') or '')[:40]}"
            )
    assert_unchanged(before, source)
    if not frames:
        return {"ok": False, "error_code": "NO_OPENING_FRAMES", "path": None}

    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as exc:
        return {"ok": False, "error_code": "PILLOW_MISSING", "error": repr(exc), "path": None}

    imgs = [Image.open(p).convert("RGB") for p in frames]
    w = max(im.width for im in imgs)
    h = max(im.height for im in imgs)
    pad = 8
    label_h = 28
    sheet = Image.new("RGB", (w * len(imgs) + pad * (len(imgs) + 1), h + label_h + pad * 3), (20, 24, 30))
    draw = ImageDraw.Draw(sheet)
    x = pad
    for im, lab in zip(imgs, labels):
        sheet.paste(im.resize((w, h)), (x, pad + label_h))
        draw.text((x, pad), lab, fill=(230, 230, 230))
        x += w + pad
    out_path.parent.mkdir(parents=True, exist_ok=True)
    assert_derived_output(source, out_path, repo=repo_root())
    # opening_contact_sheet is jpg under artifacts — *.jpg is gitignored which is fine
    sheet.save(out_path, quality=90)
    assert_unchanged(before, source)
    return {"ok": True, "path": str(out_path), "candidates": len(frames)}
