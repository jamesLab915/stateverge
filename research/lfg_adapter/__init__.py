"""LFG adapter — production must run without LFG."""

from __future__ import annotations

from typing import Any

from driving_intelligence.compute_capabilities import detect

VERDICT = "LFG_FUTURE_GPU_REQUIRED"


def availability() -> dict[str, Any]:
    caps = detect()
    return {
        "verdict": VERDICT,
        "LFG_AVAILABLE": False,
        "LFG_NOT_PRACTICAL": True,
        "LFG_FUTURE_GPU_REQUIRED": True,
        "reason": (
            "LFG (~1.45B params) is specified at ~5Hz on RTX 5090. "
            "Current machine: Apple Silicon without NVIDIA CUDA. "
            "CPU fallback exists upstream but is not practical for batch 4K driving. "
            "Interface only — production pipeline continues without LFG."
        ),
        "compute": caps,
        "functions": ["infer_geometry", "infer_camera_pose", "infer_static_scene", "infer_motion_mask"],
    }


def _na(name: str) -> dict[str, Any]:
    return {
        "status": "NOT_AVAILABLE",
        "function": name,
        "verdict": VERDICT,
        "geometry": None,
        "pose": None,
        "static_scene": None,
        "motion_mask": None,
    }


def infer_geometry(*_a, **_k) -> dict[str, Any]:
    return _na("infer_geometry")


def infer_camera_pose(*_a, **_k) -> dict[str, Any]:
    return _na("infer_camera_pose")


def infer_static_scene(*_a, **_k) -> dict[str, Any]:
    return _na("infer_static_scene")


def infer_motion_mask(*_a, **_k) -> dict[str, Any]:
    return _na("infer_motion_mask")
