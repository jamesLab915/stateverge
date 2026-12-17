"""Author OpenPose skeletons for multi-character shots.

comfyui_controlnet_aux only *extracts* poses from existing images. To force "a heavy man
stands here and a slim young man stands there", the skeleton has to be drawn from scratch,
which is what this does: COCO-18 keypoints in the colour convention SDXL OpenPose
ControlNets are trained on, composited onto a black frame.

    python3 scripts/manhua/make_pose.py --topic court_files_xue_wang_demo
    python3 scripts/manhua/make_pose.py --topic court_files_xue_wang_demo --only s23 --preview
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]

# COCO-18 order: nose, neck, Rsho, Relb, Rwri, Lsho, Lelb, Lwri, Rhip, Rkne, Rank,
#                Lhip, Lkne, Lank, Reye, Leye, Rear, Lear
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10),
         (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
LIMB_COLORS = [(153, 0, 0), (153, 51, 0), (153, 102, 0), (153, 153, 0), (102, 153, 0),
               (51, 153, 0), (0, 153, 0), (0, 153, 51), (0, 153, 102), (0, 153, 153),
               (0, 102, 153), (0, 51, 153), (0, 0, 153), (51, 0, 153), (102, 0, 153),
               (153, 0, 153), (153, 0, 102)]
JOINT_COLORS = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0),
                (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255),
                (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255),
                (255, 0, 255), (255, 0, 170), (255, 0, 85)]

# Normalised body templates. x is offset from the figure's centre line, y runs 0 (crown)
# to 1 (feet), both as a fraction of the figure's own height.
STANCES: dict[str, dict[int, tuple[float, float]]] = {
    "stand": {
        0: (0.000, 0.055), 1: (0.000, 0.130),
        2: (-0.115, 0.145), 3: (-0.145, 0.300), 4: (-0.155, 0.450),
        5: (0.115, 0.145), 6: (0.145, 0.300), 7: (0.155, 0.450),
        8: (-0.070, 0.500), 9: (-0.075, 0.720), 10: (-0.075, 0.960),
        11: (0.070, 0.500), 12: (0.075, 0.720), 13: (0.075, 0.960),
        14: (-0.025, 0.045), 15: (0.025, 0.045), 16: (-0.050, 0.052), 17: (0.050, 0.052),
    },
    # Seated: the frame is cropped at table height in most of these shots, but the
    # thighs still have to read or the figure looks amputated.
    "sit": {
        0: (0.000, 0.070), 1: (0.000, 0.165),
        2: (-0.130, 0.185), 3: (-0.170, 0.380), 4: (-0.150, 0.560),
        5: (0.130, 0.185), 6: (0.170, 0.380), 7: (0.150, 0.560),
        8: (-0.080, 0.620), 9: (-0.150, 0.800), 10: (-0.160, 0.980),
        11: (0.080, 0.620), 12: (0.150, 0.800), 13: (0.160, 0.980),
        14: (-0.028, 0.058), 15: (0.028, 0.058), 16: (-0.055, 0.066), 17: (0.055, 0.066),
    },
    # Turned away: no eyes, ears only. Keeps the ControlNet from forcing a face round.
    "back": {
        0: (0.000, 0.058), 1: (0.000, 0.130),
        2: (-0.120, 0.145), 3: (-0.150, 0.300), 4: (-0.155, 0.450),
        5: (0.120, 0.145), 6: (0.150, 0.300), 7: (0.155, 0.450),
        8: (-0.072, 0.500), 9: (-0.078, 0.720), 10: (-0.078, 0.960),
        11: (0.072, 0.500), 12: (0.078, 0.720), 13: (0.078, 0.960),
        16: (-0.052, 0.050), 17: (0.052, 0.050),
    },
}


def build_figure(spec: dict, W: int, H: int) -> dict[int, tuple[float, float]]:
    """Place one normalised template into frame pixels.

    spec: x (centre, 0-1 of width), h (height, 0-1 of frame height), stance,
          w (lateral spread multiplier -- the uncle is heavy, so his skeleton is wider),
          base (y of the feet, 0-1 of frame height), flip (mirror horizontally).
    """
    tpl = STANCES[spec.get("stance", "stand")]
    fh = spec.get("h", 0.8) * H
    cx = spec.get("x", 0.5) * W
    base = spec.get("base", 0.97) * H
    top = base - fh
    spread = spec.get("w", 1.0)
    flip = -1.0 if spec.get("flip") else 1.0
    return {k: (cx + flip * dx * spread * fh, top + dy * fh) for k, (dx, dy) in tpl.items()}


def render_pose(W: int, H: int, figures: list[dict]) -> Image.Image:
    img = Image.new("RGB", (W, H), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for spec in figures:
        pts = build_figure(spec, W, H)
        scale = spec.get("h", 0.8) * H
        limb_w = max(2, int(scale * 0.020))
        joint_r = max(2, int(scale * 0.013))
        for i, (a, b) in enumerate(LIMBS):
            if a in pts and b in pts:
                # OpenPose renders limbs as tapered ellipses; a thick line reads the same
                # to the ControlNet and avoids per-limb polygon maths.
                draw.line([pts[a], pts[b]], fill=LIMB_COLORS[i], width=limb_w)
        for k, (x, y) in pts.items():
            draw.ellipse([x - joint_r, y - joint_r, x + joint_r, y + joint_r],
                         fill=JOINT_COLORS[k])
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--preview", action="store_true",
                    help="also write a contact sheet of every pose map")
    ns = ap.parse_args()

    root = REPO / "topics" / ns.topic
    bible = json.loads((root / "bible" / "character_bible.json").read_text())
    board = json.loads((root / "script" / "storyboard.json").read_text())
    W, H = bible["style_lock"]["aspect"]
    outdir = root / "assets" / "poses"
    outdir.mkdir(parents=True, exist_ok=True)

    want = {s.strip() for s in ns.only.split(",") if s.strip()}
    made = []
    for sh in board["shots"]:
        if want and sh["id"] not in want:
            continue
        figs = sh.get("pose")
        if not figs:
            continue
        if len(figs) != len(sh.get("chars") or []):
            raise SystemExit(f"{sh['id']}: {len(figs)} pose figures but "
                             f"{len(sh.get('chars') or [])} characters -- they must match, "
                             f"and in the same left-to-right order")
        out = outdir / f"{sh['id']}.png"
        render_pose(W, H, figs).save(out)
        made.append(out)
        print(f"[pose] {sh['id']}  {len(figs)} figures -> {out.name}", flush=True)

    if ns.preview and made:
        cols = 2
        rows = math.ceil(len(made) / cols)
        tw, th = W // 2, H // 2
        sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
        for i, f in enumerate(made):
            sheet.paste(Image.open(f).resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        sp = outdir / "_contact.png"
        sheet.save(sp)
        print(f"[pose] contact sheet -> {sp}")

    print(f"[pose] {len(made)} pose map(s) written")


if __name__ == "__main__":
    main()
