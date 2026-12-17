"""Public adapter interface. Safe to import when LFG is absent."""

from research.lfg_adapter import (
    VERDICT,
    availability,
    infer_camera_pose,
    infer_geometry,
    infer_motion_mask,
    infer_static_scene,
)
