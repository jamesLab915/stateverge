#!/usr/bin/env python3
"""DaVinci Super Scale A/B compare — original vs 2x/4x, same LUT, two exports.

Imports one short clip twice (separate pool items), sets Super Scale per clip,
applies a film LUT on each timeline node 1, renders both to exports/.
Requires DaVinci Resolve running with scripting enabled.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_RESOLVE_MODULES = Path(
    "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
)
for _p in (_RESOLVE_MODULES,):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

DEFAULT_LUT = "Film Looks/Rec709 Kodak 2383 D65.cube"
RESOLVE_MEDIA_STAGING = Path(
    "/Users/ziweizhang/Movies/DaVinci Resolve Studio/superscale_test_staging"
)
PROJECT_NAME = "SuperScale_Compare_Test"
RENDER_POLL_SEC = 5.0
RENDER_MAX_WAIT_SEC = 3600


def _utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _import_dvr_script() -> Any | None:
    try:
        import DaVinciResolveScript as dvr  # type: ignore[import-not-found]

        return dvr
    except ImportError:
        spec = importlib.util.find_spec("DaVinciResolveScript")
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


def _resolve_can_list(path: Path) -> bool:
    dvr = _import_dvr_script()
    if not dvr:
        return False
    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        return False
    try:
        listing = resolve.GetMediaStorage().GetFileList(str(path.parent))
        if not listing:
            return False
        return any(str(path) == str(item) or str(path.name) in str(item) for item in listing)
    except Exception:
        return False


def _stage_for_resolve(source: Path, dest_name: str, warnings: list[str]) -> Path:
    """Resolve often cannot list/import from SV_CACHE; stage under Movies if needed."""
    if _resolve_can_list(source):
        return source
    RESOLVE_MEDIA_STAGING.mkdir(parents=True, exist_ok=True)
    staged = RESOLVE_MEDIA_STAGING / dest_name
    if not staged.exists() or staged.stat().st_mtime < source.stat().st_mtime:
        shutil.copy2(source, staged)
        warnings.append(f"Staged for Resolve import: {staged}")
    return staged


def _import_clips(project: Any, resolve: Any, paths: list[Path], warnings: list[str]) -> list[Any]:
    ms = resolve.GetMediaStorage()
    mp = project.GetMediaPool()
    clips: list[Any] = []
    for path in paths:
        p = str(path.resolve())
        batch: Any = None
        try:
            batch = ms.AddItemListToMediaPool(p)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"AddItemListToMediaPool({p}) failed: {exc}")
        if batch and isinstance(batch, list) and batch:
            clips.append(batch[0])
            continue
        try:
            batch = mp.ImportMedia([p])
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"ImportMedia({p}) failed: {exc}")
            batch = None
        if batch and isinstance(batch, list) and batch:
            clips.append(batch[0])
        else:
            warnings.append(f"Could not import clip: {p}")
    return clips


def _open_project(pm: Any, name: str, warnings: list[str]) -> Any | None:
    try:
        existing = pm.LoadProject(name)
        if existing:
            warnings.append(f"Loaded existing project: {name}")
            return existing
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"LoadProject({name!r}) failed: {exc}")
    try:
        created = pm.CreateProject(name)
        if created:
            warnings.append(f"Created project: {name}")
            return created
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"CreateProject({name!r}) failed: {exc}")
    return None


def _set_clip_super_scale(clip: Any, multiplier: int, warnings: list[str]) -> bool:
    """1=none, 2=2x, 3=3x, 4=4x."""
    try:
        ok = clip.SetClipProperty("Super Scale", multiplier)
        if ok:
            return True
        warnings.append(f"SetClipProperty Super Scale={multiplier} returned falsy")
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"SetClipProperty Super Scale failed: {exc}")
    return False


def _apply_lut(timeline: Any, lut_path: str, warnings: list[str]) -> bool:
    items: list[Any] = []
    try:
        items = timeline.GetItemListInTrack("video", 1) or []
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"GetItemListInTrack failed: {exc}")
    if not items:
        warnings.append("No video items on timeline for LUT")
        return False
    try:
        graph = items[0].GetNodeGraph()
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"TimelineItem.GetNodeGraph failed: {exc}")
        return False
    if not graph:
        return False
    try:
        ok = graph.SetLUT(1, lut_path)
        if ok:
            return True
        warnings.append(f"SetLUT node 1 returned falsy for {lut_path}")
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"SetLUT failed: {exc}")
    return False


def _configure_render(
    project: Any,
    resolve: Any,
    timeline: Any,
    output_dir: Path,
    basename: str,
    width: int,
    height: int,
    warnings: list[str],
) -> str | None:
    try:
        resolve.OpenPage("deliver")
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"OpenPage(deliver): {exc}")
    try:
        project.SetCurrentTimeline(timeline)
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"SetCurrentTimeline: {exc}")
        return None

    for pname in ("H.264 Master", "H.264", "YouTube 1080p", "Custom"):
        try:
            if project.LoadRenderPreset(pname):
                warnings.append(f"Loaded preset: {pname}")
                break
        except Exception:
            pass

    for fmt, codec in (("MP4", "H264"), ("mp4", "H264"), ("QuickTime", "H264")):
        try:
            project.SetCurrentRenderFormatAndCodec(fmt, codec)
            break
        except Exception:
            pass

    settings = {
        "SelectAllFrames": 1,
        "TargetDir": str(output_dir.resolve()),
        "CustomName": basename if not basename.lower().endswith(".mp4") else basename[:-4],
    }
    dim_settings = {**settings, "FormatWidth": width, "FormatHeight": height, "FrameRate": 30.0}
    merged = None
    for cand in (dim_settings, settings):
        try:
            if project.SetRenderSettings(cand):
                merged = cand
                break
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"SetRenderSettings exception: {exc}")
    if not merged:
        warnings.append(f"SetRenderSettings failed for {basename}")
        return None

    try:
        jid = project.AddRenderJob()
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"AddRenderJob failed: {exc}")
        return None
    if jid is None:
        return None
    return str(jid).strip() or None


def _start_render(project: Any, job_id: str, warnings: list[str]) -> bool:
    for call in (
        lambda: project.StartRendering([job_id]),
        lambda: project.StartRendering([int(job_id)]),
        lambda: project.StartRendering(job_id),
    ):
        try:
            if call():
                return True
        except Exception:
            continue
    warnings.append(f"StartRendering failed for job {job_id}")
    return False


def _poll_render(project: Any, warnings: list[str]) -> bool:
    deadline = time.time() + RENDER_MAX_WAIT_SEC
    while time.time() < deadline:
        try:
            if not project.IsRenderingInProgress():
                return True
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"IsRenderingInProgress: {exc}")
            return False
        time.sleep(RENDER_POLL_SEC)
    warnings.append("Render poll timed out")
    return False


def _probe_video(path: Path) -> dict[str, Any]:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,duration",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
        data = json.loads(out)
        st = data.get("streams", [{}])[0]
        return {
            "width": st.get("width"),
            "height": st.get("height"),
            "duration_sec": float(st.get("duration") or 0),
            "exists": path.is_file(),
            "size_bytes": path.stat().st_size if path.is_file() else 0,
        }
    except Exception as exc:  # noqa: BLE001
        return {"exists": path.is_file(), "probe_error": str(exc)}


def _render_timeline(
    project: Any,
    resolve: Any,
    timeline: Any,
    output_dir: Path,
    basename: str,
    width: int,
    height: int,
    start_render: bool,
    warnings: list[str],
) -> dict[str, Any]:
    stem = basename if basename.lower().endswith(".mp4") else f"{basename}.mp4"
    expected = output_dir / stem
    jid = _configure_render(
        project, resolve, timeline, output_dir, stem.replace(".mp4", ""), width, height, warnings
    )
    result: dict[str, Any] = {
        "basename": stem,
        "expected_path": str(expected),
        "render_job_id": jid,
        "render_started": False,
        "render_completed": False,
    }
    if not jid or not start_render:
        return result
    if _start_render(project, jid, warnings):
        result["render_started"] = True
        result["render_completed"] = _poll_render(project, warnings)
    for candidate in (expected, output_dir / f"{stem.replace('.mp4', '')}.mp4"):
        if candidate.is_file():
            result.update(_probe_video(candidate))
            result["output_path"] = str(candidate)
            break
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Super Scale A/B compare in DaVinci Resolve")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(
            "/Volumes/SV_CACHE/davinci/superscale_test/20260626_american1953/source/american1953_30s.mp4"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/Volumes/SV_CACHE/davinci/superscale_test/20260626_american1953/exports"),
    )
    parser.add_argument("--super-scale", type=int, choices=(2, 4), default=2)
    parser.add_argument("--lut", type=str, default=DEFAULT_LUT)
    parser.add_argument("--start-render", action="store_true")
    parser.add_argument(
        "--log-json",
        type=Path,
        default=Path(
            "/Volumes/SV_CACHE/davinci/superscale_test/20260626_american1953/logs/superscale_compare.json"
        ),
    )
    args = parser.parse_args(argv)

    warnings: list[str] = []
    input_path = args.input.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    log_json = args.log_json.expanduser().resolve()
    lut_path = args.lut

    payload: dict[str, Any] = {
        "timestamp": _utc_iso(),
        "input": str(input_path),
        "output_dir": str(output_dir),
        "super_scale_multiplier": args.super_scale,
        "lut_path": lut_path,
        "api_connected": False,
        "warnings": warnings,
        "exports": [],
    }

    if not input_path.is_file():
        print(f"ERROR: input not found: {input_path}", file=sys.stderr)
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)
    log_json.parent.mkdir(parents=True, exist_ok=True)

    src_w, src_h = 320, 240
    probe = _probe_video(input_path)
    if probe.get("width") and probe.get("height"):
        src_w, src_h = int(probe["width"]), int(probe["height"])

    pool_a = _stage_for_resolve(input_path, "pool_original.mp4", warnings)
    pool_b = _stage_for_resolve(input_path, f"pool_superscale_{args.super_scale}x.mp4", warnings)

    dvr = _import_dvr_script()
    if not dvr or not hasattr(dvr, "scriptapp"):
        print("ERROR: DaVinciResolveScript unavailable", file=sys.stderr)
        payload["warnings"] = warnings
        log_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 1

    resolve = dvr.scriptapp("Resolve")
    payload["api_connected"] = bool(resolve)
    if not resolve:
        print("ERROR: Resolve not running — open DaVinci Resolve first", file=sys.stderr)
        log_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 1

    pm = resolve.GetProjectManager()
    project = _open_project(pm, PROJECT_NAME, warnings)
    if not project:
        print("ERROR: could not open/create project", file=sys.stderr)
        log_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 1

    clips = _import_clips(project, resolve, [pool_a, pool_b], warnings)
    if len(clips) < 2:
        warnings.append(f"Expected 2 pool clips, got {len(clips)}")
        log_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 1

    mp = project.GetMediaPool()
    clip_orig, clip_ss = clips[0], clips[1]
    _set_clip_super_scale(clip_orig, 1, warnings)
    _set_clip_super_scale(clip_ss, args.super_scale, warnings)

    ss_w, ss_h = src_w * args.super_scale, src_h * args.super_scale

    render_dir = RESOLVE_MEDIA_STAGING / "exports"
    render_dir.mkdir(parents=True, exist_ok=True)
    warnings.append(f"Resolve render dir: {render_dir}")

    ts = datetime.now().strftime("%H%M%S")
    tl_orig = mp.CreateTimelineFromClips(f"01_original_lut_{ts}", [clip_orig])
    tl_ss = mp.CreateTimelineFromClips(f"02_superscale_{args.super_scale}x_lut_{ts}", [clip_ss])
    if not tl_orig or not tl_ss:
        warnings.append("CreateTimelineFromClips failed")
        log_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 1

    lut_ok_orig = _apply_lut(tl_orig, lut_path, warnings)
    lut_ok_ss = _apply_lut(tl_ss, lut_path, warnings)
    payload["lut_applied"] = {"original": lut_ok_orig, "superscale": lut_ok_ss}

    try:
        resolve.OpenPage("color")
    except Exception:
        pass

    try:
        project.SaveProject()
    except Exception:
        pass

    payload["exports"].append(
        _render_timeline(
            project,
            resolve,
            tl_orig,
            render_dir,
            "american1953_original_lut",
            src_w,
            src_h,
            args.start_render,
            warnings,
        )
    )
    payload["exports"].append(
        _render_timeline(
            project,
            resolve,
            tl_ss,
            render_dir,
            f"american1953_superscale_{args.super_scale}x_lut",
            ss_w,
            ss_h,
            args.start_render,
            warnings,
        )
    )

    if render_dir != output_dir:
        for exp in payload["exports"]:
            src = exp.get("output_path") or exp.get("expected_path")
            if not src:
                continue
            src_path = Path(src)
            if not src_path.is_file():
                continue
            dest = output_dir / src_path.name
            shutil.copy2(src_path, dest)
            exp["copied_to"] = str(dest)
            exp.update(_probe_video(dest))
            exp["output_path"] = str(dest)
    else:
        for exp in payload["exports"]:
            out = exp.get("output_path") or exp.get("expected_path")
            if out and Path(out).is_file():
                exp.update(_probe_video(Path(out)))

    payload["warnings"] = warnings
    payload["timestamp"] = _utc_iso()
    log_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"PROJECT={PROJECT_NAME}")
    print(f"LUT={lut_path}")
    print(f"LOG={log_json}")
    for exp in payload["exports"]:
        print(f"EXPORT={exp.get('output_path') or exp.get('expected_path')}")
    if warnings:
        print(f"WARNINGS={len(warnings)} (see {log_json})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
