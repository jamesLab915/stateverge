#!/usr/bin/env python3
"""DavinciStudioAdapter — edit_plan.json → DaVinci Folder Studio v1 CLI.

Wraps existing ``run_davinci_folder_job.py`` without modifying Studio behavior.
Autonomous Agent must not import Studio internals; go through this adapter.

Usage::

    .venv/bin/python3 scripts/nyc_auto/davinci_studio_adapter.py \\
      --from-source /path/to/clip.MP4 \\
      --content-class night_manhattan \\
      --dry-run-command

    .venv/bin/python3 scripts/nyc_auto/davinci_studio_adapter.py \\
      --edit-plan data/edit_agent/plans/<id>/edit_plan.json \\
      --dry-run-command
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
_STUDIO_RUNNER = _REPO / "scripts" / "davinci_studio" / "run_davinci_folder_job.py"
_STAGING_ROOT_PRIMARY = Path("/Volumes/SV_CACHE/davinci_studio/adapter_staging")
_STAGING_ROOT_FALLBACK = _REPO / "data" / "edit_agent" / "adapter_staging"

# Frozen Studio v1 modes — do not extend.
STUDIO_MODES = frozenset({"ferry_real", "driving_music", "shorts_cinematic"})

# Strategy / content_class → Studio mode (STEP 5)
STRATEGY_MODE_MAP: dict[str, str] = {
    "night_drive": "driving_music",
    "manhattan_drive": "driving_music",
    "highway_drive": "driving_music",
    "night_manhattan": "driving_music",
    "driving": "driving_music",
    "driving_music": "driving_music",
    "ferry": "ferry_real",
    "ferry_real": "ferry_real",
    "ferry_wind": "ferry_real",
    "short_cinematic": "shorts_cinematic",
    "shorts_cinematic": "shorts_cinematic",
    "shorts": "shorts_cinematic",
}

SCHEMA_VERSION = "1.0"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def asset_id_for(path: str | Path) -> str:
    return hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:16]


def map_strategy_mode(
    *,
    mode: str | None = None,
    content_class: str | None = None,
    production_type: str | None = None,
) -> str:
    """Map strategy labels onto frozen Studio modes."""
    for key in (mode, content_class):
        if not key:
            continue
        k = str(key).strip().lower()
        if k in STUDIO_MODES:
            return k
        if k in STRATEGY_MODE_MAP:
            return STRATEGY_MODE_MAP[k]
        if k.startswith("ferry"):
            return "ferry_real"
        if k.startswith("short"):
            return "shorts_cinematic"
        if "drive" in k or k.startswith("driving") or "manhattan" in k:
            return "driving_music"
    if str(production_type or "").lower() == "shorts":
        return "shorts_cinematic"
    return "driving_music"


def build_edit_plan(
    *,
    source_path: Path,
    content_class: str = "manhattan_drive",
    production_type: str = "long",
    strategy_version: str = "driving_value_v1",
    pick_score: float | None = None,
    duration_sec: float | None = None,
    why: str = "",
    output_name: str = "",
) -> dict[str, Any]:
    """Minimal edit_plan from a ranked source (decision → plan)."""
    source_path = source_path.expanduser().resolve()
    aid = asset_id_for(source_path)
    studio_mode = map_strategy_mode(content_class=content_class, production_type=production_type)
    end = float(duration_sec) if duration_sec is not None else 0.0
    plan: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "asset_id": aid,
        "strategy_version": strategy_version,
        "content_class": content_class,
        "production_type": production_type,
        "renderer": "davinci_folder_studio",
        "mode": studio_mode,
        "source": {"path": str(source_path), "folder": None},
        "segments": [
            {
                "start": 0.0,
                "end": end,
                "reason": "full_source_v1",
                "score": float(pick_score) if pick_score is not None else None,
            }
        ],
        "target_duration_sec": end or None,
        "audio": {
            "source_volume": None,
            "music_volume": None,
            "music_profile": content_class,
            "note": "Reserved; Studio v1 mode presets own audio behavior",
        },
        "video": {
            "fps": 30,
            "intro": False,
            "opening_strategy": "strong_scene_first",
        },
        "metadata_context": {
            "route_summary": "",
            "locations": [],
            "weather": "",
            "time_of_day": "",
        },
        "decision": {
            "why_make_this_video": why or f"Ranked source for {content_class}",
            "why_these_segments": "v1 uses full source; segment trims reserved",
            "confidence": 0.7 if pick_score is None else min(0.99, float(pick_score) / 100.0),
        },
        "output_name": (output_name or f"nyc_{content_class}_{aid}").replace(" ", "_"),
        "studio": {
            "folder_mode": studio_mode,
            "parameterized_edit_plan": False,
            "created_at": _utc(),
        },
    }
    return plan


def write_edit_plan(plan: dict[str, Any], *, repo: Path | None = None) -> Path:
    root = repo or _REPO
    aid = str(plan.get("asset_id") or "unknown")
    out_dir = root / "data" / "edit_agent" / "plans" / aid
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "edit_plan.json"
    path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def load_edit_plan(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_edit_plan(plan: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    if str(plan.get("schema_version") or "") != SCHEMA_VERSION:
        errs.append("schema_version_must_be_1.0")
    src = plan.get("source") if isinstance(plan.get("source"), dict) else {}
    sp = Path(str(src.get("path") or ""))
    sf = Path(str(src.get("folder") or "")) if src.get("folder") else None
    if not sp.is_file() and not (sf and sf.is_dir()):
        errs.append("source_path_or_folder_missing")
    if str(plan.get("renderer") or "") != "davinci_folder_studio":
        errs.append("renderer_must_be_davinci_folder_studio")
    mode = map_strategy_mode(
        mode=str(plan.get("mode") or ""),
        content_class=str(plan.get("content_class") or ""),
        production_type=str(plan.get("production_type") or ""),
    )
    if mode not in STUDIO_MODES:
        errs.append(f"invalid_studio_mode:{mode}")
    return errs


def prepare_input_folder(plan: dict[str, Any]) -> Path:
    """Stage a folder Studio can scan — only selected sources (symlinks).

    Does not modify original media. Studio remains folder-based.
    """
    src = plan.get("source") if isinstance(plan.get("source"), dict) else {}
    if src.get("folder"):
        folder = Path(str(src["folder"])).expanduser().resolve()
        if folder.is_dir():
            return folder

    path = Path(str(src.get("path") or "")).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"source_missing:{path}")

    aid = str(plan.get("asset_id") or asset_id_for(path))
    stage = _STAGING_ROOT_PRIMARY / aid
    try:
        stage.mkdir(parents=True, exist_ok=True)
    except OSError:
        stage = _STAGING_ROOT_FALLBACK / aid
        stage.mkdir(parents=True, exist_ok=True)
    # Clear previous symlinks only (never delete real files)
    for child in stage.iterdir():
        if child.is_symlink() or child.is_file():
            try:
                child.unlink()
            except OSError:
                pass
    link = stage / path.name
    if link.exists() or link.is_symlink():
        link.unlink()
    os.symlink(path, link)
    return stage


def plan_to_studio_args(plan: dict[str, Any]) -> dict[str, Any]:
    """Translate edit_plan → inputs for run_davinci_folder_job (no Studio import)."""
    errs = validate_edit_plan(plan)
    if errs:
        return {"ok": False, "errors": errs}

    studio_mode = map_strategy_mode(
        mode=str(plan.get("mode") or ""),
        content_class=str(plan.get("content_class") or ""),
        production_type=str(plan.get("production_type") or ""),
    )
    input_folder = prepare_input_folder(plan)
    output_name = str(plan.get("output_name") or plan.get("asset_id") or "nyc_edit")
    if output_name.lower().endswith(".mp4"):
        output_name = output_name[:-4]

    # Reserved parameterized fields — intentionally not passed to Studio v1.
    reserved = {
        "audio": plan.get("audio"),
        "video": plan.get("video"),
        "segments": plan.get("segments"),
        "parameterized_applied": False,
        "note": "Studio v1 uses mode presets only; segments/audio/video reserved for future",
    }

    py = _REPO / ".venv" / "bin" / "python3"
    exe = str(py) if py.is_file() else sys.executable
    cmd = [
        exe,
        str(_STUDIO_RUNNER),
        "--input",
        str(input_folder),
        "--mode",
        studio_mode,
        "--output-name",
        output_name,
    ]
    return {
        "ok": True,
        "input_folder": str(input_folder),
        "mode": studio_mode,
        "output_name": output_name,
        "command": cmd,
        "command_str": " ".join(shlex.quote(c) for c in cmd),
        "reserved": reserved,
        "edit_plan_asset_id": plan.get("asset_id"),
        "studio_runner": str(_STUDIO_RUNNER),
    }


def run_adapter(
    plan: dict[str, Any],
    *,
    dry_run_command: bool = True,
    invoke_studio_dry_run: bool = False,
) -> dict[str, Any]:
    """Build Studio command from plan. Default: do not render."""
    mapped = plan_to_studio_args(plan)
    if not mapped.get("ok"):
        return mapped
    out = {
        "ok": True,
        "adapter": "davinci_studio_adapter_v1",
        "dry_run_command": dry_run_command,
        "invoke_studio_dry_run": invoke_studio_dry_run,
        **mapped,
        "at": _utc(),
    }
    if invoke_studio_dry_run and not dry_run_command:
        # Explicit opt-in: call Studio --dry-run (no MP4 write)
        import subprocess

        cmd = list(mapped["command"]) + ["--dry-run"]
        r = subprocess.run(cmd, cwd=str(_REPO), capture_output=True, text=True)
        out["studio_dry_run_rc"] = r.returncode
        out["studio_stdout_tail"] = (r.stdout or "")[-2000:]
        out["command_with_dry_run"] = " ".join(shlex.quote(c) for c in cmd)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--edit-plan", type=Path, help="Path to edit_plan.json")
    ap.add_argument("--from-source", type=Path, help="Build minimal plan from a source file")
    ap.add_argument("--content-class", default="manhattan_drive")
    ap.add_argument("--production-type", default="long", choices=("long", "shorts"))
    ap.add_argument("--output-name", default="")
    ap.add_argument("--pick-score", type=float, default=None)
    ap.add_argument(
        "--dry-run-command",
        action="store_true",
        help="Only print / return Studio command (default behavior if set)",
    )
    ap.add_argument(
        "--invoke-studio-dry-run",
        action="store_true",
        help="Also call Studio with --dry-run (no large MP4 render)",
    )
    ap.add_argument("--write-plan", action="store_true", help="Persist edit_plan.json under data/edit_agent/plans/")
    args = ap.parse_args()

    if args.edit_plan:
        plan = load_edit_plan(args.edit_plan.expanduser().resolve())
    elif args.from_source:
        src = args.from_source.expanduser().resolve()
        dur = None
        try:
            import subprocess
            import shutil

            ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
            r = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "csv=p=0", str(src)],
                capture_output=True, text=True, timeout=60, check=False,
            )
            if r.returncode == 0 and (r.stdout or "").strip():
                dur = float((r.stdout or "").strip())
        except Exception:
            dur = None
        plan = build_edit_plan(
            source_path=src,
            content_class=args.content_class,
            production_type=args.production_type,
            pick_score=args.pick_score,
            duration_sec=dur,
            output_name=args.output_name,
        )
    else:
        ap.error("provide --edit-plan or --from-source")
        return 2

    if args.write_plan or args.from_source:
        plan_path = write_edit_plan(plan, repo=_REPO)
    else:
        plan_path = None

    result = run_adapter(
        plan,
        dry_run_command=True,
        invoke_studio_dry_run=bool(args.invoke_studio_dry_run),
    )
    result["edit_plan_path"] = str(plan_path) if plan_path else None
    result["edit_plan"] = plan
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("command_str"):
        print("\n# STUDIO_COMMAND")
        print(result["command_str"])
        if args.invoke_studio_dry_run:
            print(result.get("command_with_dry_run") or "")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
