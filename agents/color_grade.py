#!/usr/bin/env python3
"""StateVerge — automatic Apple Log / ProRes Log → Rec.709 color grading.

Primary (Resolve): Node 1 = Color Space Transform via exported DRX still
  (Rec.2020 Apple Log → Rec.709 Gamma 2.4, tone mapping OFF); Node 2 = creative LUT.
Fallback (ffmpeg): CST-equivalent technical restore LUT + creative LUT + NR → sharpen.

Output naming: {stem}_{preset}_rec709.mp4 (source files never modified).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "color_grade.json"
DEFAULT_PRESETS = REPO_ROOT / "config" / "color_grade_presets.json"
DEFAULT_OUTPUT_ROOT = Path("/Volumes/SV_TRANSFER/graded")
VIDEO_EXTENSIONS = {".mov", ".mp4", ".m4v", ".mkv"}

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"

_LOG: logging.Logger | None = None


def _utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def setup_logging(log_path: Path | None = None) -> logging.Logger:
    global _LOG
    if _LOG is not None:
        return _LOG
    logger = logging.getLogger("stateverge.color_grade")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    _LOG = logger
    return logger


def log() -> logging.Logger:
    return _LOG or setup_logging()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or DEFAULT_CONFIG
    if not cfg_path.is_file():
        return {
            "output_root": str(DEFAULT_OUTPUT_ROOT),
            "log_file": "logs/color_grade.log",
            "presets_file": str(DEFAULT_PRESETS),
        }
    return load_json(cfg_path)


def load_presets(path: Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_PRESETS
    data = load_json(p)
    presets = data.get("presets") or {}
    if not presets:
        raise ValueError(f"no presets in {p}")
    return presets


def output_path_for(
    input_video: Path,
    output_root: Path,
    *,
    preset_id: str = "",
    suffix: str = "_rec709",
) -> Path:
    output_root.mkdir(parents=True, exist_ok=True)
    tag = f"_{preset_id}" if preset_id else ""
    return output_root / f"{input_video.stem}{tag}{suffix}.mp4"


def _graded_output_stem_tags(preset_ids: set[str] | None = None) -> tuple[str, ...]:
    tags = ("_rec709", "_graded")
    if preset_ids:
        tags = tags + tuple(f"_{pid}" for pid in sorted(preset_ids))
    return tags


def discover_videos(
    path: Path,
    *,
    extensions: set[str] | None = None,
    preset_ids: set[str] | None = None,
) -> list[Path]:
    ext = extensions or VIDEO_EXTENSIONS
    path = path.expanduser().resolve()
    if path.is_file():
        return [path] if path.suffix.lower() in ext and not path.name.startswith("._") else []
    if not path.is_dir():
        return []
    skip_tags = _graded_output_stem_tags(preset_ids)
    out: list[Path] = []
    for p in sorted(path.rglob("*")):
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in ext:
            continue
        if any(tag in p.stem for tag in skip_tags):
            continue
        out.append(p.resolve())
    return out


def _probe_stream_color(path: Path) -> dict[str, str]:
    try:
        r = subprocess.run(
            [
                FFPROBE,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,pix_fmt,color_space,color_transfer,color_primaries",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        if r.returncode != 0:
            return {}
        data = json.loads(r.stdout or "{}")
        stream = (data.get("streams") or [{}])[0]
        return {k: str(stream.get(k) or "") for k in ("codec_name", "pix_fmt", "color_space", "color_transfer", "color_primaries")}
    except (OSError, json.JSONDecodeError, subprocess.TimeoutExpired):
        return {}


def detect_input_color_profile(path: Path) -> str:
    """Classify source for ffmpeg restore: Apple Log HEVC, Apple Log ProRes, or HLG ProRes."""
    meta = _probe_stream_color(path)
    codec = meta.get("codec_name", "").lower()
    transfer = meta.get("color_transfer", "").lower()
    if codec == "prores":
        if transfer in {"arib-std-b67", "bt2020-10"}:
            return "hlg_prores"
        return "apple_log_prores"
    return "apple_log_hevc"


def _stats_norm_denominator(pix_fmt: str) -> float:
    if "12" in pix_fmt:
        return 4095.0
    if "10" in pix_fmt:
        return 1023.0
    return 255.0


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def _apple_log_to_linear(v: float) -> float:
    """Apple Log Profile decode → scene-linear (Rec.2020), per Apple whitepaper constants."""
    x = max(0.0, float(v))
    if x < 0.092864125:
        return x / 6.0
    return (pow(2, (x - 0.385537) / 0.247189) - 0.052272) / 5.555556


def _linear_to_rec709(v: float) -> float:
    """Scene-linear → Rec.709 display (BT.1886)."""
    x = max(0.0, float(v))
    if x <= 0.0031308:
        return 12.92 * x
    return 1.055 * pow(x, 1.0 / 2.4) - 0.055


def _apple_log_to_rec709_neutral(v: float) -> float:
    """Technical Apple Log → Rec.709, zero creative (restore only)."""
    return _clamp(_linear_to_rec709(_apple_log_to_linear(v)))


def _apple_log_to_display(v: float, *, shadow_lift: float, contrast: float, gamma: float) -> float:
    """Approximate Apple Log → display-referred (Rec.709-ish) per channel 0..1."""
    x = max(0.0, float(v))
    if shadow_lift <= 0.001 and contrast == 1.0 and gamma == 1.0:
        return _apple_log_to_rec709_neutral(x)
    lin = (pow(x, 0.52) * 1.08) + shadow_lift * (1.0 - x)
    lin = (lin - 0.5) * contrast + 0.5
    if gamma != 1.0:
        lin = pow(_clamp(lin), 1.0 / max(0.01, gamma))
    return _clamp(lin)


def write_apple_log_restore_lut(path: Path, *, size: int = 33) -> Path:
    """Node 1 technical restore: Apple Log → Rec.709, no creative grade."""

    def _rgb(r: float, g: float, b: float) -> tuple[float, float, float]:
        return (
            _apple_log_to_rec709_neutral(r),
            _apple_log_to_rec709_neutral(g),
            _apple_log_to_rec709_neutral(b),
        )

    return _write_cube_rgb(path, title="Apple Log → Rec.709 restore", rgb_fn=_rgb, size=size)


def ensure_apple_log_restore_lut(cfg: dict[str, Any] | None = None) -> Path:
    """CST-equivalent technical restore LUT for ffmpeg (Apple Log Profile → Rec.709)."""
    c = cfg or load_config()
    rel = str(c.get("apple_log_to_rec709_lut") or "config/luts/Apple_Log_to_Rec709.cube")
    out = _resolve_lut_file(rel) or (REPO_ROOT / rel)
    if out.is_file() and out.stat().st_size > 1000:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    write_apple_log_restore_lut(out)
    log().info("generated CST-equivalent restore LUT (ffmpeg): %s", out)
    return out


@dataclass
class LutSet:
    """DaVinci node 1 (CST/restore) + node 2 (creative look), or single combined LUT."""

    base: Path | None
    creative: Path
    two_node: bool = False
    restore_method: str = "lut"


def _restore_cfg(cfg: dict[str, Any] | None) -> dict[str, Any]:
    c = cfg or {}
    raw = c.get("restore")
    if isinstance(raw, dict):
        return dict(raw)
    return {"method": "cst_equivalent_lut", "ffmpeg_fallback": "cst_equivalent_lut"}


def _resolve_cst_drx_path(cfg: dict[str, Any] | None) -> Path | None:
    rc = _restore_cfg(cfg)
    rel = str(rc.get("resolve_drx_template") or "").strip()
    return _resolve_lut_file(rel) if rel else None


def _cst_settings(cfg: dict[str, Any] | None) -> dict[str, Any]:
    cst = _restore_cfg(cfg).get("cst") or {}
    if not isinstance(cst, dict):
        cst = {}
    return {
        "input_color_space": str(cst.get("input_color_space") or "Rec.2020"),
        "input_gamma": str(cst.get("input_gamma") or "Apple Log"),
        "output_color_space": str(cst.get("output_color_space") or "Rec.709"),
        "output_gamma": str(cst.get("output_gamma") or "Gamma 2.4"),
        "tone_mapping": bool(cst.get("tone_mapping", False)),
    }


def apply_resolve_apple_log_rcm(project: Any, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Configure Resolve project color management: Apple Log → Rec.709 (built-in CST equivalent)."""
    cst = _cst_settings(cfg)
    tone = "None" if not cst["tone_mapping"] else "DaVinci"
    settings: dict[str, str] = {
        "isAutoColorManage": "1",
        "colorScienceMode": "davinciYRGBColorManaged",
        "separateColorSpaceAndGamma": "1",
        "colorSpaceInput": cst["input_color_space"],
        "colorSpaceInputGamma": cst["input_gamma"],
        "colorSpaceTimeline": cst["output_color_space"],
        "colorSpaceTimelineGamma": cst["output_gamma"],
        "colorSpaceOutput": cst["output_color_space"],
        "colorSpaceOutputGamma": cst["output_gamma"],
        "colorSpaceOutputToneMapping": tone,
        "colorSpaceOutputGamutMapping": "None",
    }
    applied: dict[str, Any] = {}
    for key, value in settings.items():
        ok = bool(project.SetSetting(key, value))
        applied[key] = {"ok": ok, "requested": value, "current": project.GetSetting(key)}
    critical = (
        "colorSpaceInput",
        "colorSpaceInputGamma",
        "colorSpaceTimeline",
        "colorSpaceOutput",
    )
    ok = all(applied[k]["ok"] and applied[k]["current"] == applied[k]["requested"] for k in critical)
    return {"ok": ok, "method": "resolve_rcm", "cst": cst, "settings": applied}


def _resolve_restore_method(cfg: dict[str, Any] | None, *, drx: Path | None) -> str:
    method = str(_restore_cfg(cfg).get("method") or "resolve_rcm").strip().lower()
    if method in {"resolve_rcm", "resolve_cst_rcm", "rcm"}:
        return "resolve_rcm"
    if method.startswith("resolve_cst") and drx is not None and drx.is_file():
        return "resolve_cst_drx"
    if method.startswith("resolve_cst"):
        log().info("CST DRX missing; using Resolve built-in RCM (Apple Log → Rec.709)")
        return "resolve_rcm"
    return method or "cst_equivalent_lut"


def _import_to_media_pool(resolve: Any, media_pool: Any, input_video: Path) -> list[Any]:
    """Import clip into Media Pool (ImportMedia → MediaStorage → ASCII staging copy)."""
    path = str(input_video.resolve())
    imported = media_pool.ImportMedia([path])
    if imported:
        return list(imported)

    storage = resolve.GetMediaStorage() if hasattr(resolve, "GetMediaStorage") else None
    if storage is not None and hasattr(storage, "AddItemListToMediaPool"):
        try:
            imported = storage.AddItemListToMediaPool([path])
            if imported:
                return list(imported)
        except Exception as exc:  # noqa: BLE001
            log().warning("MediaStorage import failed for %s: %s", input_video.name, exc)

    staging_root = Path("/Volumes/SV_TRANSFER/_color_grade_staging")
    if not staging_root.parent.is_dir():
        staging_root = REPO_ROOT / "data" / "color_grade_staging"
    staging_root.mkdir(parents=True, exist_ok=True)
    staged = staging_root / f"{input_video.stem}{input_video.suffix.lower()}"
    if not staged.is_file() or staged.stat().st_size != input_video.stat().st_size:
        log().info("staging import copy: %s → %s", input_video.name, staged.name)
        shutil.copy2(input_video, staged)
    for importer in (
        lambda p: media_pool.ImportMedia([p]),
        lambda p: storage.AddItemListToMediaPool([p]) if storage is not None else [],
    ):
        try:
            imported = importer(str(staged.resolve()))
            if imported:
                return list(imported)
        except Exception:  # noqa: BLE001
            continue
    return []


def _apply_resolve_cst_drx(graph: Any, drx_path: Path) -> bool:
    """Apply Resolve CST restore from exported DRX still (replaces node graph)."""
    if not hasattr(graph, "ApplyGradeFromDRX"):
        return False
    try:
        return bool(graph.ApplyGradeFromDRX(str(drx_path.resolve()), 0))
    except Exception:  # noqa: BLE001
        return False


def _lut_esc(path: Path) -> str:
    return str(path).replace("\\", "/").replace(":", "\\:")


def _preset_uses_two_node(preset: dict[str, Any]) -> bool:
    return bool(preset.get("two_node")) and isinstance(preset.get("base"), dict)


def _preset_base(preset: dict[str, Any]) -> dict[str, Any]:
    if _preset_uses_two_node(preset):
        return dict(preset["base"])
    return {
        "shadow_lift": float(preset.get("shadow_lift") or 0.015),
        "contrast": float(preset.get("contrast") or 1.0),
        "saturation": float(preset.get("saturation") or 1.0),
        "warmth": float(preset.get("warmth") or 0.0),
        "highlight_rolloff": float(preset.get("highlight_rolloff") or 0.97),
        "gamma": float(preset.get("gamma") or 1.0),
    }


def _preset_creative(preset: dict[str, Any]) -> dict[str, Any]:
    if _preset_uses_two_node(preset):
        return dict(preset["creative"])
    return {
        "contrast_pct": max(0.0, (float(preset.get("contrast") or 1.0) - 1.0) * 100.0),
        "pivot": 0.43,
        "saturation_pct": max(0.0, (float(preset.get("saturation") or 1.0) - 1.0) * 100.0),
        "midtone_detail": float(preset.get("midtone_detail") or 0.0),
        "sharpen": float(preset.get("sharpen") or 0.0),
        "shadows_pct": 0.0,
        "highlights_pct": 0.0,
        "temperature": float(preset.get("warmth") or 0.0),
        "green_shift": 0.0,
        "black_point": 0.0,
        "highlight_rolloff": float(preset.get("highlight_rolloff") or 0.97),
    }


def _apply_creative_channel(v: float, creative: dict[str, Any]) -> float:
    pivot = float(creative.get("pivot") or 0.43)
    contrast_mult = 1.0 + float(creative.get("contrast_pct") or 0.0) / 100.0
    v = (v - pivot) * contrast_mult + pivot

    shadows_pct = float(creative.get("shadows_pct") or 0.0)
    if shadows_pct and v < pivot:
        t = 1.0 - (v / max(pivot, 0.01))
        v = v + (shadows_pct / 100.0) * t * pivot

    highlights_pct = float(creative.get("highlights_pct") or 0.0)
    if highlights_pct and v > pivot:
        t = (v - pivot) / max(1.0 - pivot, 0.01)
        v = v + (highlights_pct / 100.0) * t * (1.0 - pivot)

    bp = float(creative.get("black_point") or 0.0)
    if bp > 0.0:
        v = _clamp((v - bp) / max(1.0 - bp, 0.01))

    hr = float(creative.get("highlight_rolloff") or 1.0)
    if hr < 1.0:
        v = _clamp(v * hr + (1.0 - hr) * v * v)
    return _clamp(v)


def _apply_creative_rgb(r: float, g: float, b: float, creative: dict[str, Any]) -> tuple[float, float, float]:
    ro = _apply_creative_channel(r, creative)
    go = _apply_creative_channel(g, creative)
    bo = _apply_creative_channel(b, creative)

    temp = float(creative.get("temperature") or 0.0)
    green_shift = float(creative.get("green_shift") or 0.0)
    ro = _clamp(ro + temp)
    go = _clamp(go + green_shift)
    bo = _clamp(bo - temp * 0.55)

    sat_mult = 1.0 + float(creative.get("saturation_pct") or 0.0) / 100.0
    luma = 0.2126 * ro + 0.7152 * go + 0.0722 * bo
    ro = _clamp(luma + (ro - luma) * sat_mult)
    go = _clamp(luma + (go - luma) * sat_mult)
    bo = _clamp(luma + (bo - luma) * sat_mult)

    lift = float(creative.get("clarity_lift") or 0.0)
    if lift > 0.0:

        def _lift_ch(ch: float) -> float:
            if 0.12 < ch < 0.78:
                return _clamp(ch + lift * (1.0 - abs(ch - 0.45) / 0.45))
            return ch

        ro, go, bo = _lift_ch(ro), _lift_ch(go), _lift_ch(bo)
    return ro, go, bo


def _write_cube_rgb(
    path: Path,
    *,
    title: str,
    rgb_fn: Callable[[float, float, float], tuple[float, float, float]],
    size: int = 33,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# StateVerge — {title}", f'TITLE "StateVerge {title}"', f"LUT_3D_SIZE {size}"]
    inv = 1.0 / max(1, size - 1)
    for bi in range(size):
        for gi in range(size):
            for ri in range(size):
                r, g, b = ri * inv, gi * inv, bi * inv
                ro, go, bo = rgb_fn(r, g, b)
                lines.append(f"{ro:.6f} {go:.6f} {bo:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_base_lut(path: Path, base: dict[str, Any], *, label: str = "base", size: int = 33) -> Path:
    """Node 1: clean Apple Log → Rec.709."""
    shadow_lift = float(base.get("shadow_lift") or 0.012)
    contrast = float(base.get("contrast") or 1.0)
    gamma = float(base.get("gamma") or 1.0)

    def _rgb(r: float, g: float, b: float) -> tuple[float, float, float]:
        return (
            _apple_log_to_display(r, shadow_lift=shadow_lift, contrast=contrast, gamma=gamma),
            _apple_log_to_display(g, shadow_lift=shadow_lift, contrast=contrast, gamma=gamma),
            _apple_log_to_display(b, shadow_lift=shadow_lift, contrast=contrast, gamma=gamma),
        )

    return _write_cube_rgb(path, title=f"{label} base Log→Rec709", rgb_fn=_rgb, size=size)


def write_creative_lut(path: Path, creative: dict[str, Any], *, label: str = "creative", size: int = 33) -> Path:
    """Node 2: display-referred creative grade (contrast / sat / temp / black point)."""

    def _rgb(r: float, g: float, b: float) -> tuple[float, float, float]:
        return _apply_creative_rgb(r, g, b, creative)

    return _write_cube_rgb(path, title=f"{label} creative", rgb_fn=_rgb, size=size)


def write_cube_lut(path: Path, preset: dict[str, Any], *, size: int = 33) -> Path:
    """Single-node fallback: bake log→Rec.709 + creative in one LUT."""
    base = _preset_base(preset)
    creative = _preset_creative(preset)
    shadow_lift = float(base.get("shadow_lift") or 0.015)
    contrast = float(base.get("contrast") or 1.0)
    gamma = float(base.get("gamma") or 1.0)

    def _rgb(r: float, g: float, b: float) -> tuple[float, float, float]:
        ro = _apple_log_to_display(r, shadow_lift=shadow_lift, contrast=contrast, gamma=gamma)
        go = _apple_log_to_display(g, shadow_lift=shadow_lift, contrast=contrast, gamma=gamma)
        bo = _apple_log_to_display(b, shadow_lift=shadow_lift, contrast=contrast, gamma=gamma)
        return _apply_creative_rgb(ro, go, bo, creative)

    label = str(preset.get("label") or preset.get("_id") or "grade")
    return _write_cube_rgb(path, title=label, rgb_fn=_rgb, size=size)


def _resolve_lut_file(path_str: str) -> Path | None:
    """Resolve LUT path from preset/config (absolute, ~, or repo-relative)."""
    raw = str(path_str or "").strip()
    if not raw:
        return None
    candidates = [Path(raw).expanduser(), REPO_ROOT / raw]
    for p in candidates:
        if p.is_file():
            return p.resolve()
    return None


def resolve_lut_set(
    preset: dict[str, Any],
    lut_cache_dir: Path,
    *,
    cfg: dict[str, Any] | None = None,
) -> LutSet:
    """Build LUT set for Resolve node 1+2 or ffmpeg dual-lut chain.

    Node 1 priority: preset.base_lut_file → config apple_log_to_rec709_lut → generated neutral.
    Node 2: generated creative LUT (look only, no log transform).
    """
    custom = str(preset.get("lut_file") or "").strip()
    if custom:
        p = _resolve_lut_file(custom)
        if p is not None:
            return LutSet(base=None, creative=p, two_node=False)

    pid = str(preset.get("_id") or "grade")
    two_node = _preset_uses_two_node(preset)
    if two_node:
        base_override = str(preset.get("base_lut_file") or "").strip()
        if not base_override and isinstance(preset.get("base"), dict):
            base_override = str(preset["base"].get("lut_file") or "").strip()
        if not base_override and cfg:
            base_override = str(cfg.get("apple_log_to_rec709_lut") or "").strip()

        restore_lut = _resolve_lut_file(base_override) if base_override else None
        drx = _resolve_cst_drx_path(cfg)
        restore_method = _resolve_restore_method(cfg, drx=drx)

        if restore_method == "resolve_rcm":
            restore_lut = None
        elif restore_method == "resolve_cst_drx":
            restore_lut = None
        elif restore_lut is None and cfg:
            try:
                restore_lut = ensure_apple_log_restore_lut(cfg)
                restore_method = "cst_equivalent_lut"
            except OSError:
                restore_lut = None
                restore_method = "generated_base"
        else:
            restore_method = "lut_file" if restore_lut else "generated_base"

        creative_path = lut_cache_dir / f"{pid}_creative.cube"
        write_creative_lut(creative_path, _preset_creative(preset), label=pid)

        if restore_method == "resolve_rcm":
            log().info(
                "node1 restore: Resolve RCM %s %s → %s %s",
                _cst_settings(cfg)["input_color_space"],
                _cst_settings(cfg)["input_gamma"],
                _cst_settings(cfg)["output_color_space"],
                _cst_settings(cfg)["output_gamma"],
            )
            return LutSet(
                base=None,
                creative=creative_path,
                two_node=True,
                restore_method="resolve_rcm",
            )

        if restore_method == "resolve_cst_drx" and drx is not None:
            log().info("node1 restore: Resolve CST DRX %s", drx.name)
            return LutSet(
                base=None,
                creative=creative_path,
                two_node=True,
                restore_method="resolve_cst_drx",
            )

        if restore_lut is not None:
            log().info("node1 restore: CST-equivalent LUT %s", restore_lut.name)
            return LutSet(
                base=restore_lut,
                creative=creative_path,
                two_node=True,
                restore_method=restore_method,
            )

        log().warning(
            "no restore DRX/LUT; using generated base for %s "
            "(export CST DRX to config/color_grade/templates/AppleLog_CST_Restore.drx)",
            pid,
        )
        base_path = lut_cache_dir / f"{pid}_base.cube"
        write_base_lut(base_path, _preset_base(preset), label=pid)
        return LutSet(
            base=base_path,
            creative=creative_path,
            two_node=True,
            restore_method="generated_base",
        )

    combined = lut_cache_dir / f"{pid}.cube"
    write_cube_lut(combined, preset)
    return LutSet(base=None, creative=combined, two_node=False)


def resolve_lut_path(preset: dict[str, Any], lut_cache_dir: Path) -> Path:
    """Backward-compatible single LUT path (combined or creative-only)."""
    return resolve_lut_set(preset, lut_cache_dir).creative


def _denoise_cfg(preset: dict[str, Any]) -> dict[str, Any]:
    raw = preset.get("denoise")
    if isinstance(raw, dict):
        return dict(raw)
    strength = float(preset.get("denoise_strength") or 0.0)
    return {
        "strength": strength,
        "chroma_boost": 1.6,
        "temporal": strength * 0.65,
        "atadenoise": True,
    }


def _ffmpeg_denoise_filters(preset: dict[str, Any]) -> list[str]:
    """Spatial + temporal denoise; chroma weighted heavier for cleaner skies."""
    cfg = _denoise_cfg(preset)
    strength = float(cfg.get("strength") or 0.0)
    if strength < 0.05:
        return []

    chroma_boost = float(cfg.get("chroma_boost") or 1.6)
    temporal = float(cfg.get("temporal") or strength * 0.65)
    luma_mult = float(cfg.get("luma_mult") or 1.0)
    luma_s = (1.0 + strength * 2.2) * luma_mult
    luma_t = (2.0 + temporal * 5.0) * luma_mult
    chroma_s = luma_s * chroma_boost
    chroma_t = luma_t * chroma_boost * 0.85

    out: list[str] = []
    if cfg.get("atadenoise", True):
        a = min(0.09, 0.012 + strength * 0.07)
        b = a * 0.55
        c = a * 1.25
        d = a * 0.75
        out.append(f"atadenoise={a:.3f}:{b:.3f}:{c:.3f}:{d:.3f}")
    out.append(f"hqdn3d={luma_s:.1f}:{luma_t:.1f}:{chroma_s:.1f}:{chroma_t:.1f}")
    return out


def _ffmpeg_clarity_filters(creative: dict[str, Any]) -> list[str]:
    """Midtone airiness without lifting black floor (通透)."""
    lift = float(creative.get("clarity_lift") or 0.0)
    if lift < 0.01:
        return []
    gamma = max(0.85, 1.0 - lift * 0.45)
    return [f"eq=gamma={gamma:.3f}:contrast=1.03:saturation=0.98:brightness=0.01"]


def _ffmpeg_sharpen_filters(creative: dict[str, Any], preset: dict[str, Any]) -> list[str]:
    """Sharpen only after denoise; prefer CAS (less grain pop than unsharp)."""
    out: list[str] = []
    cas = float(creative.get("cas_strength") or preset.get("cas_strength") or 0.0)
    sharpen = float(creative.get("sharpen") or preset.get("sharpen") or 0.0)

    if cas > 0.01:
        out.append(f"cas={min(1.0, cas):.2f}")
    elif sharpen > 0.01:
        out.append(f"unsharp=5:5:{min(0.3, sharpen * 0.55):.3f}:5:5:0.0")

    detail = float(creative.get("midtone_detail") or preset.get("midtone_detail") or 0.0)
    if detail > 1.0:
        amt = min(0.28, detail / 220.0)
        out.append(f"unsharp=11:11:{amt:.3f}:11:11:0.0")
    return out


def _ffmpeg_post_eq_filters(preset: dict[str, Any]) -> list[str]:
    raw = preset.get("post_eq")
    if not isinstance(raw, dict):
        return []
    gamma = float(raw.get("gamma") or 1.0)
    saturation = float(raw.get("saturation") or 1.0)
    contrast = float(raw.get("contrast") or 1.0)
    if abs(gamma - 1.0) < 0.005 and abs(saturation - 1.0) < 0.005 and abs(contrast - 1.0) < 0.005:
        return []
    return [f"eq=gamma={gamma:.3f}:saturation={saturation:.3f}:contrast={contrast:.3f}"]


def ffmpeg_filter_chain(
    preset: dict[str, Any],
    lut_set: LutSet,
    *,
    input_profile: str = "apple_log_hevc",
) -> str:
    """vf chain: restore → creative LUT → denoise → polish → 4K scale."""
    parts: list[str] = []
    if input_profile == "hlg_prores":
        parts.append("colorspace=all=bt709:fast=0:iall=bt2020:itrc=bt2020-10:format=yuv420p")
    elif input_profile == "apple_log_prores":
        parts.append("format=yuv444p")

    if input_profile != "hlg_prores" and lut_set.two_node and lut_set.base is not None:
        parts.append(f"lut3d=file='{_lut_esc(lut_set.base)}'")
    parts.append(f"lut3d=file='{_lut_esc(lut_set.creative)}'")

    creative = _preset_creative(preset)
    parts.extend(_ffmpeg_denoise_filters(preset))
    parts.extend(_ffmpeg_clarity_filters(creative))
    parts.extend(_ffmpeg_sharpen_filters(creative, preset))
    parts.extend(_ffmpeg_post_eq_filters(preset))

    parts.append(
        "scale=3840:2160:force_original_aspect_ratio=decrease,"
        "pad=3840:2160:(ow-iw)/2:(oh-ih)/2,format=yuv420p"
    )
    return ",".join(parts)


def probe_duration(path: Path) -> float:
    try:
        r = subprocess.run(
            [
                FFPROBE,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return max(0.0, float((r.stdout or "").strip()))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def grade_with_ffmpeg(
    input_video: Path,
    output_video: Path,
    preset: dict[str, Any],
    *,
    cfg: dict[str, Any],
    lut_cache_dir: Path,
) -> dict[str, Any]:
    lut_set = resolve_lut_set(preset, lut_cache_dir, cfg=cfg)
    input_profile = detect_input_color_profile(input_video)
    if lut_set.two_node and lut_set.base is None and lut_set.restore_method == "resolve_rcm":
        try:
            restore_lut = ensure_apple_log_restore_lut(cfg)
            lut_set = LutSet(
                base=restore_lut,
                creative=lut_set.creative,
                two_node=True,
                restore_method="cst_equivalent_lut",
            )
        except OSError:
            pass
    if input_profile == "hlg_prores":
        lut_set = LutSet(
            base=None,
            creative=lut_set.creative,
            two_node=True,
            restore_method="hlg_colorspace",
        )
    ff = cfg.get("ffmpeg") or {}
    vf = ffmpeg_filter_chain(preset, lut_set, input_profile=input_profile)
    log().info("ffmpeg input profile: %s", input_profile)
    output_video.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_video.with_suffix(".tmp.mp4")
    cmd = [
        FFMPEG,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_video),
        "-vf",
        vf,
        "-c:v",
        str(ff.get("video_codec") or "libx264"),
        "-preset",
        str(ff.get("preset") or "medium"),
        "-crf",
        str(ff.get("crf") or 18),
        "-c:a",
        str(ff.get("audio_codec") or "aac"),
        "-b:a",
        str(ff.get("audio_bitrate") or "192k"),
        "-pix_fmt",
        str(ff.get("pix_fmt") or "yuv420p"),
        "-movflags",
        str(ff.get("movflags") or "+faststart"),
        str(tmp),
    ]
    log().info("ffmpeg grade: %s → %s", input_video.name, output_video.name)
    t0 = time.time()
    src_dur = probe_duration(input_video)
    src_gb = input_video.stat().st_size / (1024**3) if input_video.is_file() else 0.0
    timeout = int(max(
        float(ff.get("timeout_sec") or 7200),
        src_dur * 12.0 + 3600,
        src_gb * 120,
    ))
    log().info("ffmpeg timeout: %ds (src %.0fs, %.1fGB)", timeout, src_dur, src_gb)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "")[-1500:]
        if tmp.is_file():
            tmp.unlink(missing_ok=True)
        return {"ok": False, "backend": "ffmpeg", "error": tail, "cmd": cmd[:8]}
    tmp.replace(output_video)
    return {
        "ok": True,
        "backend": "ffmpeg",
        "output": str(output_video),
        "bytes": output_video.stat().st_size,
        "duration_sec": probe_duration(output_video),
        "elapsed_sec": round(time.time() - t0, 1),
        "lut_base": str(lut_set.base) if lut_set.base else None,
        "lut_creative": str(lut_set.creative),
        "two_node": lut_set.two_node,
    }


def _configure_resolve_paths() -> None:
    studio = REPO_ROOT / "scripts" / "davinci_studio"
    if studio.is_dir() and str(studio) not in sys.path:
        sys.path.insert(0, str(studio))
    try:
        from resolve_paths import configure_resolve_paths  # type: ignore[import-not-found]

        configure_resolve_paths()
    except ImportError:
        pass


def probe_resolve() -> dict[str, Any]:
    _configure_resolve_paths()
    try:
        from resolve_bridge import probe_resolve_api  # type: ignore[import-not-found]

        return probe_resolve_api()
    except ImportError as exc:
        return {"api_available": False, "resolve_connected": False, "warnings": [str(exc)]}


def _sanitize_name(name: str, *, max_len: int = 64) -> str:
    import re

    cleaned = re.sub(r"[^\w\-]+", "_", name.strip(), flags=re.UNICODE)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_") or "SV_ColorGrade"
    return cleaned[:max_len]


def grade_with_resolve(
    input_video: Path,
    output_video: Path,
    preset: dict[str, Any],
    *,
    cfg: dict[str, Any],
    lut_cache_dir: Path,
) -> dict[str, Any]:
    status = probe_resolve()
    if not status.get("api_available") or not status.get("resolve_connected"):
        return {"ok": False, "backend": "resolve", "error": "resolve_unavailable", "status": status}

    _configure_resolve_paths()
    try:
        import DaVinciResolveScript as dvr  # type: ignore[import-not-found]
        from resolve_bridge import open_or_create_resolve_project, sanitize_resolve_name  # type: ignore[import-not-found]
    except ImportError as exc:
        return {"ok": False, "backend": "resolve", "error": f"import_failed:{exc}"}

    resolve_cfg = cfg.get("resolve") or {}
    lut_set = resolve_lut_set({**preset, "_id": f"resolve_{preset.get('_id', 'grade')}"}, lut_cache_dir, cfg=cfg)
    warnings: list[str] = []
    project_name = sanitize_resolve_name(
        f"{resolve_cfg.get('project_prefix', 'SV_ColorGrade_')}{input_video.stem}"
    )
    t0 = time.time()

    try:
        resolve = dvr.scriptapp("Resolve")
        pm = resolve.GetProjectManager()
        project, pmeta = open_or_create_resolve_project(pm, project_name, warnings)
        if project is None:
            return {"ok": False, "backend": "resolve", "error": "project_create_failed", "meta": pmeta}

        rcm_result: dict[str, Any] | None = None
        if lut_set.restore_method in {"resolve_rcm", "resolve_cst_drx"}:
            rcm_result = apply_resolve_apple_log_rcm(project, cfg)
            if not rcm_result.get("ok"):
                warnings.append("resolve_rcm_partial:some project color settings did not apply")

        media_pool = project.GetMediaPool()
        imported = _import_to_media_pool(resolve, media_pool, input_video)
        if not imported:
            return {"ok": False, "backend": "resolve", "error": "import_failed", "warnings": warnings}

        tl_name = sanitize_resolve_name(f"grade_{input_video.stem}")
        timeline = media_pool.CreateEmptyTimeline(tl_name)
        if not timeline:
            return {"ok": False, "backend": "resolve", "error": "timeline_create_failed"}
        if hasattr(project, "SetCurrentTimeline"):
            project.SetCurrentTimeline(timeline)
        if not media_pool.AppendToTimeline(imported):
            warnings.append("append_to_timeline_failed")

        # Node 1: CST (DRX) or restore LUT; Node 2: creative look
        lut_applied: dict[str, Any] = {"node1": False, "node2": False, "restore_method": lut_set.restore_method}
        cst_cfg = _restore_cfg(cfg).get("cst") or {}
        drx_path = _resolve_cst_drx_path(cfg)
        try:
            items = timeline.GetItemListInTrack("video", 1) if hasattr(timeline, "GetItemListInTrack") else []
            if items:
                item = items[0]
                graph = item.GetNodeGraph() if hasattr(item, "GetNodeGraph") else None

                if (
                    lut_set.restore_method == "resolve_cst_drx"
                    and drx_path is not None
                    and graph is not None
                    and _apply_resolve_cst_drx(graph, drx_path)
                ):
                    lut_applied["node1"] = "cst_drx"
                    lut_applied["cst"] = cst_cfg
                    creative_node = 2
                    if hasattr(graph, "GetNumNodes"):
                        creative_node = 2 if int(graph.GetNumNodes() or 1) >= 2 else 1
                    if hasattr(graph, "SetLUT"):
                        lut_applied["node2"] = bool(
                            graph.SetLUT(creative_node, str(lut_set.creative.resolve()))
                        )
                elif lut_set.restore_method == "resolve_rcm" and graph is not None and hasattr(graph, "SetLUT"):
                    lut_applied["node1"] = "rcm"
                    lut_applied["cst"] = cst_cfg
                    lut_applied["rcm"] = rcm_result
                    lut_applied["node2"] = bool(graph.SetLUT(1, str(lut_set.creative.resolve())))
                elif graph is not None and hasattr(graph, "SetLUT"):
                    if lut_set.two_node and lut_set.base is not None:
                        lut_applied["node1"] = bool(graph.SetLUT(1, str(lut_set.base.resolve())))
                        lut_applied["node2"] = bool(graph.SetLUT(2, str(lut_set.creative.resolve())))
                    else:
                        lut_applied["node1"] = bool(graph.SetLUT(1, str(lut_set.creative.resolve())))
                elif hasattr(item, "SetLUT"):
                    if lut_set.two_node and lut_set.base is not None:
                        lut_applied["node1"] = bool(item.SetLUT(1, str(lut_set.base.resolve())))
                        lut_applied["node2"] = bool(item.SetLUT(2, str(lut_set.creative.resolve())))
                    else:
                        lut_applied["node1"] = bool(item.SetLUT(1, str(lut_set.creative.resolve())))
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"set_lut:{exc!r}")
        if lut_set.restore_method == "resolve_cst_drx" and drx_path is None:
            warnings.append("cst_drx_missing:fallback to resolve_rcm or run setup-apple-log-rcm")

        output_video.parent.mkdir(parents=True, exist_ok=True)
        settings = {
            "TargetDir": str(output_video.parent),
            "CustomName": output_video.stem,
            "Format": "mp4",
            "VideoCodec": str(resolve_cfg.get("video_codec") or "H264"),
            "AudioCodec": str(resolve_cfg.get("audio_codec") or "AAC"),
            "ResolutionWidth": int(resolve_cfg.get("width") or 3840),
            "ResolutionHeight": int(resolve_cfg.get("height") or 2160),
            "FrameRate": float(resolve_cfg.get("frame_rate") or 30.0),
        }
        if hasattr(project, "SetRenderSettings"):
            project.SetRenderSettings(settings)
        job_id = project.AddRenderJob() if hasattr(project, "AddRenderJob") else None
        started = False
        if hasattr(project, "StartRendering"):
            try:
                started = bool(project.StartRendering(job_id)) if job_id else bool(project.StartRendering())
            except TypeError:
                started = bool(project.StartRendering())

        if not started:
            return {"ok": False, "backend": "resolve", "error": "render_start_failed", "warnings": warnings}

        timeout = float(resolve_cfg.get("render_timeout_sec") or 7200)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if output_video.is_file() and output_video.stat().st_size > 4096:
                in_prog = False
                if hasattr(project, "IsRenderingInProgress"):
                    in_prog = bool(project.IsRenderingInProgress())
                if not in_prog:
                    break
            time.sleep(2.0)

        ok = output_video.is_file() and output_video.stat().st_size > 4096
        return {
            "ok": ok,
            "backend": "resolve",
            "output": str(output_video) if ok else None,
            "bytes": output_video.stat().st_size if ok else 0,
            "lut_applied": lut_applied,
            "lut_base": str(lut_set.base) if lut_set.base else None,
            "lut_creative": str(lut_set.creative),
            "two_node": lut_set.two_node,
            "project": project_name,
            "warnings": warnings,
            "elapsed_sec": round(time.time() - t0, 1),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "backend": "resolve", "error": repr(exc), "warnings": warnings}


@dataclass
class GradeJob:
    input_path: Path
    output_path: Path
    preset_id: str
    preset: dict[str, Any]
    status: str = "pending"
    backend: str | None = None
    error: str | None = None
    result: dict[str, Any] = field(default_factory=dict)


@dataclass
class GradeBatchResult:
    jobs: list[GradeJob]
    dry_run: bool = False
    skipped: int = 0
    succeeded: int = 0
    failed: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "skipped": self.skipped,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "jobs": [
                {
                    "input": str(j.input_path),
                    "output": str(j.output_path),
                    "preset": j.preset_id,
                    "status": j.status,
                    "backend": j.backend,
                    "error": j.error,
                    "result": j.result,
                }
                for j in self.jobs
            ],
        }


def run_color_grade(
    *,
    input_path: Path,
    preset_id: str,
    batch: bool = False,
    force: bool = False,
    dry_run: bool = False,
    prefer_resolve: bool = True,
    config_path: Path | None = None,
    output_root: Path | None = None,
    on_progress: Callable[[GradeJob], None] | None = None,
) -> GradeBatchResult:
    cfg = load_config(config_path)
    presets = load_presets(Path(str(cfg.get("presets_file") or DEFAULT_PRESETS)))
    if preset_id not in presets:
        raise ValueError(f"unknown preset {preset_id!r}; choose from {list(presets)}")

    log_file = REPO_ROOT / str(cfg.get("log_file") or "logs/color_grade.log")
    setup_logging(log_file)

    out_root = Path(output_root or cfg.get("output_root") or DEFAULT_OUTPUT_ROOT).expanduser()
    suffix = str(cfg.get("output_suffix") or "_rec709")
    ext_set = {str(e).lower() for e in (cfg.get("video_extensions") or VIDEO_EXTENSIONS)}

    videos = discover_videos(input_path, extensions=ext_set, preset_ids=set(presets.keys()))
    if not videos:
        log().warning("no videos found under %s", input_path)
        return GradeBatchResult(jobs=[], dry_run=dry_run)

    preset = dict(presets[preset_id])
    preset["_id"] = preset_id

    lut_cache = Path(tempfile.gettempdir()) / "stateverge_color_grade_luts"
    lut_cache.mkdir(parents=True, exist_ok=True)

    jobs: list[GradeJob] = []
    for src in videos:
        dst = output_path_for(src, out_root, preset_id=preset_id, suffix=suffix)
        job = GradeJob(input_path=src, output_path=dst, preset_id=preset_id, preset=preset)
        if dst.is_file() and not force:
            job.status = "skipped"
            job.error = "output_exists"
            jobs.append(job)
            if on_progress:
                on_progress(job)
            continue
        if dry_run:
            job.status = "dry_run"
            jobs.append(job)
            if on_progress:
                on_progress(job)
            continue
        jobs.append(job)

    result = GradeBatchResult(jobs=jobs, dry_run=dry_run)
    for job in jobs:
        if job.status in ("skipped", "dry_run"):
            if job.status == "skipped":
                result.skipped += 1
                log().info("skip (exists): %s", job.output_path)
            continue

        grade_result: dict[str, Any] | None = None
        if prefer_resolve:
            grade_result = grade_with_resolve(
                job.input_path, job.output_path, job.preset, cfg=cfg, lut_cache_dir=lut_cache
            )
        if not grade_result or not grade_result.get("ok"):
            if grade_result and grade_result.get("error"):
                log().warning("resolve failed (%s); ffmpeg fallback", grade_result.get("error"))
            grade_result = grade_with_ffmpeg(
                job.input_path, job.output_path, job.preset, cfg={**cfg, "_force": force}, lut_cache_dir=lut_cache
            )

        job.result = grade_result
        job.backend = str(grade_result.get("backend") or "")
        if grade_result.get("ok"):
            job.status = "ok"
            result.succeeded += 1
            log().info(
                "OK [%s] %s → %s (%s bytes)",
                job.backend,
                job.input_path.name,
                job.output_path.name,
                grade_result.get("bytes", 0),
            )
        else:
            job.status = "failed"
            job.error = str(grade_result.get("error") or "unknown")
            result.failed += 1
            log().error("FAIL %s: %s", job.input_path.name, job.error)
        if on_progress:
            on_progress(job)

    log().info(
        "batch done: ok=%d skipped=%d failed=%d dry_run=%s",
        result.succeeded,
        result.skipped,
        result.failed,
        dry_run,
    )
    return result
