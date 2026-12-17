"""Lip-synced talking shots for each character's dialogue, via a local Wav2Lip.

Why photoreal portraits and not the manhua keyframes: Wav2Lip's face detector (s3fd) does
not fire on the illustrated renders at all, and forcing it with a manual box makes it
rebuild the whole face box from a 96x96 latent -- which erases the ink line work that is
the entire point of the style. Both models are trained on photographic faces. So talking
shots use `portrait` from the character bible.

    python3 scripts/manhua/make_talking.py --topic court_files_xue_wang_demo
    python3 scripts/manhua/make_talking.py --topic court_files_xue_wang_demo --only s23
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
W2L = Path("/Volumes/SV_CACHE/talkinghead/Wav2Lip")
W2L_PY = Path("/Volumes/SV_CACHE/talkinghead/w2lenv/bin/python")
W2L_CKPT = W2L / "checkpoints" / "wav2lip_gan.pth"


def preflight() -> None:
    for p, what in ((W2L, "Wav2Lip checkout"), (W2L_PY, "Wav2Lip venv python"),
                    (W2L_CKPT, "wav2lip_gan.pth")):
        if not p.exists():
            sys.exit(f"missing {what}: {p}\nSee scripts/manhua/README.md for the setup.")


def talk(portrait: Path, audio: Path, out: Path, pads: tuple[int, int, int, int],
         resize: int, fps: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(W2L_PY), "inference.py",
           "--checkpoint_path", str(W2L_CKPT),
           "--face", str(portrait.resolve()),
           "--audio", str(audio.resolve()),
           "--outfile", str(out.resolve()),
           "--nosmooth",                       # a still frame has nothing to smooth across
           "--pads", *[str(v) for v in pads],  # extra chin room, or the jaw gets clipped
           "--resize_factor", str(resize),
           "--fps", str(fps)]          # still-image input: wav2lip picks the output rate
    r = subprocess.run(cmd, cwd=W2L, capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        tail = (r.stderr or r.stdout)[-1200:]
        sys.exit(f"wav2lip failed for {out.name}:\n{tail}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--only", default="", help="comma-separated shot ids")
    ap.add_argument("--pads", default="0,20,0,0",
                    help="wav2lip --pads as top,bottom,left,right")
    ap.add_argument("--resize-factor", type=int, default=1)
    ap.add_argument("--fps", type=int, default=30, help="match the film's frame rate")
    ap.add_argument("--force", action="store_true")
    ns = ap.parse_args()
    preflight()

    root = REPO / "topics" / ns.topic
    bible = json.loads((root / "bible" / "character_bible.json").read_text())
    board = json.loads((root / "script" / "storyboard.json").read_text())
    idx = json.loads((root / "audio" / "lines_index.json").read_text())
    portraits = {c["id"]: root / c["portrait"] for c in bible["characters"]
                 if c.get("portrait")}
    outdir = root / "assets" / "talking"
    outdir.mkdir(parents=True, exist_ok=True)

    want = {s.strip() for s in ns.only.split(",") if s.strip()}
    jobs = []
    for sh in board["shots"]:
        if want and sh["id"] not in want:
            continue
        for e in idx.get(sh["id"], []):
            if e["who"] == "narrator":
                continue
            p = portraits.get(e["who"])
            if p is None or not p.exists():
                sys.exit(f"no portrait for {e['who']} (bible.characters[].portrait)")
            jobs.append((sh["id"], e, p))

    pads = tuple(int(v) for v in ns.pads.split(","))
    todo = [j for j in jobs if ns.force
            or not (outdir / f"{j[0]}_{j[1]['i']}_{j[1]['who']}.mp4").exists()]
    print(f"[talk] dialogue lines {len(jobs)}  to render {len(todo)}  pads={pads}",
          flush=True)

    made = []
    for n, (sid, e, portrait) in enumerate(todo, 1):
        out = outdir / f"{sid}_{e['i']}_{e['who']}.mp4"
        print(f"[talk] ({n}/{len(todo)}) {sid}.{e['i']} {e['who']:7} "
              f"{e['sec']:4.1f}s  <- {portrait.name}", flush=True)
        talk(portrait, root / "audio" / "vo" / e["file"], out, pads, ns.resize_factor, ns.fps)
        made.append(out)

    manifest = outdir / "talking_manifest.json"
    rows = {}
    if manifest.exists():
        rows = {r["file"]: r for r in json.loads(manifest.read_text())}
    for sid, e, portrait in jobs:
        f = outdir / f"{sid}_{e['i']}_{e['who']}.mp4"
        if f.exists():
            rows[f.name] = {"shot": sid, "i": e["i"], "who": e["who"],
                            "file": f.name, "portrait": str(portrait.relative_to(root)),
                            "sec": e["sec"]}
    manifest.write_text(json.dumps(sorted(rows.values(),
                                          key=lambda r: (r["shot"], r["i"])),
                                   ensure_ascii=False, indent=2))
    print(f"[talk] {len(rows)} clip(s); manifest -> "
          f"{manifest.relative_to(REPO)}")


if __name__ == "__main__":
    main()
