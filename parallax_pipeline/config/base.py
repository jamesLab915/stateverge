"""Shared, profile-independent settings + helpers.

Everything here is constant across style profiles: paths, runtime knobs,
tooling, and the functions that resolve per-clip paths and validate the
environment. Profiles (config/profile_*.py) layer model + prompt + sampler
choices on top of these via `config.load_profile()`.

Nothing is hardcoded in the stage modules; they receive a flat `cfg` dict
built from base + the selected profile.
"""

from __future__ import annotations

import os
import urllib.request

# ---------------------------------------------------------------------------
# Runtime knobs (same for every profile)
# ---------------------------------------------------------------------------
COMFYUI_URL = "http://127.0.0.1:8188"

FPS = 12                       # frame sampling rate (fractional ok, e.g. 0.1)
FORMAT = "shorts"              # "shorts" = 1080x1920, "landscape" = 1920x1080

FRAME_DELAY_SECONDS = 2        # pause between frames to ease MPS memory pressure

DEPTHFLOW_DURATION = 8         # seconds for the parallax loop
DEPTHFLOW_FPS = 30
PARALLAX_INTENSITY = 0.3       # 0.1 subtle, 0.5 dramatic

# Canny fallback thresholds (used only if LineArtPreprocessor is unavailable).
CANNY_LOW_THRESHOLD = 100
CANNY_HIGH_THRESHOLD = 200
PREPROCESSOR_RESOLUTION = 512

# ---------------------------------------------------------------------------
# Stylization runtime (profile-independent bits)
# ---------------------------------------------------------------------------
CONTROLNET_STRENGTH = 0.8
SEED = 1234567890
FRAME_TIMEOUT_SECONDS = 600    # max wait for a single frame
POLL_INTERVAL_SECONDS = 1.0    # /history poll interval

# Downscale extracted frames so the longest edge is at most this many pixels
# before stylization (SD 1.5 is happiest around 512-1024 px). 0 disables it.
EXTRACT_LONG_EDGE = 1024

# ---------------------------------------------------------------------------
# Tooling
# ---------------------------------------------------------------------------
FFMPEG_BIN = "ffmpeg"
FFPROBE_BIN = "ffprobe"
COMFYUI_HOME = os.path.expanduser("~/ComfyUI")
COMFYUI_START_CMD = "cd ~/ComfyUI && python3 main.py --force-fp16"

# Path to the ComfyUI workflow template (lives in the package parent dir).
_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_DIR = os.path.dirname(_PKG_DIR)
WORKFLOW_JSON = os.path.join(_PROJECT_DIR, "workflow.json")

# ---------------------------------------------------------------------------
# Storage layout (NVMe cache volume)
# ---------------------------------------------------------------------------
MODEL_ROOT = "/Volumes/SV_CACHE/comfyui_models"
CHECKPOINTS_DIR = os.path.join(MODEL_ROOT, "checkpoints")
CONTROLNET_DIR = os.path.join(MODEL_ROOT, "controlnet")

# Auto-derived per-clip working + delivery roots; output dirs include profile.
WORK_ROOT = "/Volumes/SV_CACHE/parallax_work"
DELIVERABLES_ROOT = "/Volumes/SV_CACHE/parallax_deliverables"

# ---------------------------------------------------------------------------
# Resolution + sampler maps
# ---------------------------------------------------------------------------
RESOLUTIONS = {
    "shorts": (1080, 1920),
    "landscape": (1920, 1080),
}

# Friendly profile sampler name -> (ComfyUI sampler_name, scheduler).
SAMPLER_MAP = {
    "euler_a": ("euler_ancestral", "normal"),
    "euler": ("euler", "normal"),
    "dpmpp_2m": ("dpmpp_2m", "normal"),
    "dpm_2m_karras": ("dpmpp_2m", "karras"),
    "dpmpp_2m_karras": ("dpmpp_2m", "karras"),
    "dpmpp_sde": ("dpmpp_sde", "normal"),
    "dpmpp_sde_karras": ("dpmpp_sde", "karras"),
    "ddim": ("ddim", "normal"),
}
_DEFAULT_SAMPLER = ("euler_ancestral", "normal")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def base_dict() -> dict:
    """Return all UPPERCASE base settings as a flat dict."""
    out = {}
    for key, value in globals().items():
        if key.isupper() and not key.startswith("_"):
            out[key] = value
    return out


def resolve_sampler(sampler: str) -> tuple[str, str]:
    """Map a friendly sampler name to (sampler_name, scheduler) for ComfyUI."""
    return SAMPLER_MAP.get((sampler or "").lower().strip(), _DEFAULT_SAMPLER)


def output_resolution(cfg: dict) -> tuple[int, int]:
    """Return (width, height) for the configured FORMAT."""
    fmt = cfg.get("FORMAT", FORMAT)
    if fmt not in RESOLUTIONS:
        raise ValueError(f"Unknown FORMAT={fmt!r}. Use one of: {sorted(RESOLUTIONS)}")
    return RESOLUTIONS[fmt]


def resolve_paths(
    cfg: dict,
    input_video: str,
    work_dir: str | None = None,
    output_dir: str | None = None,
) -> dict:
    """Fill in all per-clip paths on `cfg`, derived from the input + profile.

    Output/work directories auto-include the profile name:
        {DELIVERABLES_ROOT}/{clip_name}_{profile}/
        {WORK_ROOT}/{clip_name}_{profile}/
    Explicit work_dir / output_dir override the auto-derived locations.
    Mutates and returns `cfg`.
    """
    input_video = os.path.abspath(os.path.expanduser(input_video))
    cfg["INPUT_VIDEO"] = input_video

    clip = os.path.splitext(os.path.basename(input_video))[0] or "clip"
    profile = cfg.get("PROFILE", "default")
    tag = f"{clip}_{profile}"

    wd = work_dir or os.path.join(cfg.get("WORK_ROOT", WORK_ROOT), tag)
    od = output_dir or os.path.join(cfg.get("DELIVERABLES_ROOT", DELIVERABLES_ROOT), tag)
    wd = os.path.abspath(os.path.expanduser(wd))
    od = os.path.abspath(os.path.expanduser(od))

    cfg["WORK_DIR"] = wd
    cfg["OUTPUT_DIR"] = od
    cfg["FRAMES_DIR"] = os.path.join(wd, "frames")
    cfg["STYLIZED_DIR"] = os.path.join(wd, "stylized")
    cfg["KEYFRAME_PATH"] = os.path.join(wd, "keyframe.png")
    cfg["FINAL_VIDEO"] = os.path.join(od, "final_output.mp4")
    cfg["PARALLAX_RAW"] = os.path.join(od, "parallax_raw.mp4")
    cfg["FAILED_FRAMES_LOG"] = os.path.join(cfg["STYLIZED_DIR"], "failed_frames.txt")

    w, h = output_resolution(cfg)
    cfg["WIDTH"], cfg["HEIGHT"] = w, h
    return cfg


def ensure_dirs(cfg: dict) -> None:
    """Create all working/output directories for this run."""
    for key in ("WORK_DIR", "OUTPUT_DIR", "FRAMES_DIR", "STYLIZED_DIR"):
        if cfg.get(key):
            os.makedirs(cfg[key], exist_ok=True)
    if cfg.get("KEYFRAME_PATH"):
        os.makedirs(os.path.dirname(cfg["KEYFRAME_PATH"]), exist_ok=True)


def comfyui_reachable(url: str, timeout: float = 5.0) -> bool:
    """Return True if the ComfyUI server answers /system_stats."""
    base = url.rstrip("/")
    try:
        with urllib.request.urlopen(f"{base}/system_stats", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def model_paths(cfg: dict) -> tuple[str, str]:
    """Return absolute (checkpoint_path, controlnet_path) for this cfg."""
    ckpt = os.path.join(cfg.get("CHECKPOINTS_DIR", CHECKPOINTS_DIR), cfg["SD_MODEL"])
    cn = os.path.join(cfg.get("CONTROLNET_DIR", CONTROLNET_DIR), cfg["CONTROLNET_MODEL"])
    return ckpt, cn


def validate(cfg: dict, require_comfyui: bool = True) -> list[str]:
    """Return a list of human-readable startup errors (empty == all good).

    Checks (per spec):
        1. ComfyUI reachable (only when require_comfyui).
        2. SD_MODEL file exists on disk.
        3. CONTROLNET_MODEL file exists on disk.
    """
    errors: list[str] = []

    if require_comfyui and not comfyui_reachable(cfg["COMFYUI_URL"]):
        errors.append(
            f"ComfyUI not reachable at {cfg['COMFYUI_URL']}. "
            f"Start it with: {cfg['COMFYUI_START_CMD']}"
        )

    ckpt, cn = model_paths(cfg)
    if not os.path.isfile(ckpt):
        errors.append(f"SD model not found: {ckpt}")
    if not os.path.isfile(cn):
        errors.append(f"ControlNet model not found: {cn}")

    return errors
