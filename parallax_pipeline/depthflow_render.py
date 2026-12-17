"""Step 4: turn the stylized keyframe into a parallax loop with DepthFlow.

DepthFlow estimates a depth map for the still image and animates a camera over
it, producing a 2.5D parallax video. We add a subtle zoom plus a horizontal
drift so the cityscape feels alive.

Two execution paths, tried in order:
    1. DepthFlow Python API (preferred) -- import paths vary across versions,
       so several are attempted.
    2. DepthFlow CLI via subprocess (fallback).

Output: OUTPUT_DIR/parallax_raw.mp4
"""

from __future__ import annotations

import os
import shutil
import subprocess


class DepthFlowError(RuntimeError):
    pass


def _not_installed_message() -> str:
    return "DepthFlow is not installed. Install it with:\n    pip install depthflow"


def _import_depthscene():
    """Return the DepthScene class from whichever module path exists."""
    errors = []
    for module_path, attr in (
        ("DepthFlow.Scene", "DepthScene"),
        ("DepthFlow", "DepthScene"),
        ("depthflow.scene", "DepthScene"),
        ("depthflow", "DepthScene"),
    ):
        try:
            mod = __import__(module_path, fromlist=[attr])
            return getattr(mod, attr)
        except (ImportError, AttributeError) as exc:  # noqa: PERF203
            errors.append(f"{module_path}.{attr}: {exc}")
    raise ImportError("; ".join(errors))


def _render_via_api(cfg: dict, output_path: str) -> bool:
    """Try the Python API. Returns True on success, False if unavailable."""
    try:
        DepthScene = _import_depthscene()
    except ImportError:
        return False

    width, height = cfg["WIDTH"], cfg["HEIGHT"]

    try:
        try:
            scene = DepthScene(backend="headless")
        except TypeError:
            scene = DepthScene()

        scene.input(image=cfg["KEYFRAME_PATH"])

        # Parallax depth / intensity. Newer DepthFlow exposes scene.state.height.
        try:
            scene.state.height = float(cfg["PARALLAX_INTENSITY"])
        except Exception:
            pass

        # Subtle zoom + horizontal drift. The animation API differs across
        # versions, so try the high-level presets, then fall back silently.
        _apply_motion(cfg, scene)

        scene.main(
            output=output_path,
            fps=cfg["DEPTHFLOW_FPS"],
            time=cfg["DEPTHFLOW_DURATION"],
            width=width,
            height=height,
        )
    except TypeError:
        # Older/newer signature of main(): try a minimal call.
        scene.main(output=output_path)
    except Exception as exc:  # noqa: BLE001
        print(f"[depthflow] Python API failed ({exc}); trying CLI fallback.")
        return False

    if os.path.isfile(output_path):
        print(f"[depthflow] Rendered via Python API -> {output_path}")
        return True
    return False


def _apply_motion(cfg: dict, scene) -> None:
    """Best-effort subtle zoom + horizontal drift via the DepthFlow API."""
    intensity = float(cfg["PARALLAX_INTENSITY"])
    try:
        from DepthFlow.Animation import Animation  # type: ignore

        # Gentle zoom in/out and a slow side drift.
        scene.config.animation.add(Animation.Zoom(intensity=0.15 * intensity + 0.05))
        scene.config.animation.add(Animation.Horizontal(intensity=intensity))
        return
    except Exception:
        pass

    # Fallback: directly nudge state values if the preset API is unavailable.
    for attr, value in (
        ("zoom", 1.0 + 0.1 * intensity),
        ("offset_x", intensity),
        ("isometric", 0.2),
    ):
        try:
            setattr(scene.state, attr, value)
        except Exception:
            pass


def _render_via_cli(cfg: dict, output_path: str) -> bool:
    """Fallback: invoke the depthflow CLI."""
    exe = shutil.which("depthflow")
    if exe is None:
        return False

    width, height = cfg["WIDTH"], cfg["HEIGHT"]
    cmd = [
        exe,
        "input", "--image", cfg["KEYFRAME_PATH"],
        "main",
        "--output", output_path,
        "--fps", str(cfg["DEPTHFLOW_FPS"]),
        "--time", str(cfg["DEPTHFLOW_DURATION"]),
        "--width", str(width),
        "--height", str(height),
    ]
    print(f"[depthflow] Running CLI: {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise DepthFlowError(
            "DepthFlow CLI failed:\n"
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    if os.path.isfile(output_path):
        print(f"[depthflow] Rendered via CLI -> {output_path}")
        return True
    raise DepthFlowError("DepthFlow CLI finished but produced no output file.")


def render_parallax(cfg: dict, force: bool = False) -> str:
    """Render the parallax loop. Returns the output path."""
    if not os.path.isfile(cfg["KEYFRAME_PATH"]):
        raise DepthFlowError(
            f"Keyframe not found: {cfg['KEYFRAME_PATH']}. Run select_keyframe first."
        )

    output_path = cfg["PARALLAX_RAW"]
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if os.path.isfile(output_path) and not force:
        print(f"[depthflow] {output_path} already exists -- skip (--force to redo).")
        return output_path

    if _render_via_api(cfg, output_path):
        return output_path
    if _render_via_cli(cfg, output_path):
        return output_path

    raise DepthFlowError(_not_installed_message())


if __name__ == "__main__":
    import sys
    from config import ensure_dirs, load_profile, resolve_paths

    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 depthflow_render.py <input_video> [profile]")
    _cfg = load_profile(sys.argv[2] if len(sys.argv) > 2 else "anime")
    resolve_paths(_cfg, sys.argv[1])
    ensure_dirs(_cfg)
    render_parallax(_cfg)
