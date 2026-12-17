"""MUSIC_GENERATION_ADAPTER — unified brief → audio backend."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from public_domain_music.config import AUDIO_ROOT, DEFAULT_SUNO_DURATION_SEC, GENERATIONS_DIR, SUNO_PROMPTS_PATH


def briefs_to_suno_entries(briefs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert SONG_BRIEF list to suno_batch_auto prompt entries."""
    entries: list[dict[str, Any]] = []
    by_source: dict[str, list[dict[str, Any]]] = {}
    for b in briefs:
        by_source.setdefault(b["source_track_id"], []).append(b)

    for source_id, group in by_source.items():
        cat = f"pdcn_v1_{source_id}"
        variants = []
        for b in sorted(group, key=lambda x: x.get("version_label", "A")):
            style = f"{b['tipsy_style']} tipsy lounge, {b['target_bpm']} BPM, {b['instrumentation']}"
            variant = {
                "title": f"{b['hook_target']} · 微醺 {b['version_label']}",
                "style": style,
                "prompt": b["generation_prompt"],
            }
            if b.get("lyrics"):
                variant["lyrics"] = b["lyrics"]
            variants.append(variant)

        entry: dict[str, Any] = {
            "category": cat,
            "style": group[0]["instrumentation"],
            "prompt": group[0]["generation_prompt"],
            "title": variants[0]["title"],
            "public_domain_cover": True,
            "skip_lyrics_check": True,
            "no_vocals": group[0].get("no_vocals", False),
            "duration_sec": int(group[0].get("target_duration_sec") or DEFAULT_SUNO_DURATION_SEC),
            "target": len(variants),
            "n_songs": 1,
            "wait_sec": 360,
            "submit_gap": 15,
            "batch_delay": 20,
            "prompt_variants": variants,
        }
        if group[0].get("lyrics"):
            entry["lyrics"] = group[0]["lyrics"]
            entry["no_vocals"] = False
        entries.append(entry)
    return entries


def write_suno_prompts(briefs: list[dict[str, Any]]) -> Path:
    GENERATIONS_DIR.mkdir(parents=True, exist_ok=True)
    entries = briefs_to_suno_entries(briefs)
    SUNO_PROMPTS_PATH.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "backend": "suno_batch_auto",
        "entries": len(entries),
        "total_variants": len(briefs),
        "prompts_path": str(SUNO_PROMPTS_PATH),
        "library_root": str(AUDIO_ROOT),
    }
    (GENERATIONS_DIR / "generation_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return SUNO_PROMPTS_PATH


def run_suno_generation(*, dry_run: bool = False, prompts_path: Path | None = None) -> dict[str, Any]:
    """Invoke existing Suno UI batch backend."""
    repo = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo / "scripts" / "suno"))
    from suno_env import suno_batch_cmd

    prompts_file = prompts_path or SUNO_PROMPTS_PATH
    AUDIO_ROOT.mkdir(parents=True, exist_ok=True)
    cmd = suno_batch_cmd(
        prompts_file=prompts_file,
        library_root=AUDIO_ROOT,
        repo_root=repo,
    )
    result: dict[str, Any] = {"cmd": cmd, "dry_run": dry_run, "success": False, "stdout": "", "stderr": ""}
    if dry_run:
        result["success"] = True
        return result

    env = os.environ.copy()
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / "Library/Caches/ms-playwright"))
    env.setdefault("SUNO_UI_ONLY", "1")
    env.setdefault("SUNO_HEADLESS", "1")

    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(repo), timeout=3600)
    result["stdout"] = proc.stdout[-8000:] if proc.stdout else ""
    result["stderr"] = proc.stderr[-4000:] if proc.stderr else ""
    result["returncode"] = proc.returncode
    result["success"] = proc.returncode == 0
    return result


def collect_generated_audio() -> list[Path]:
    """Gather MP3/WAV from library root category subfolders."""
    exts = {".mp3", ".wav", ".m4a", ".flac"}
    files: list[Path] = []
    if not AUDIO_ROOT.exists():
        return files
    for p in sorted(AUDIO_ROOT.rglob("*")):
        if p.is_file() and p.suffix.lower() in exts and not p.name.startswith("._"):
            files.append(p)
    return files
