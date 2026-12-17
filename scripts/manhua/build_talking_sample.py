"""Cut a talking-character sample from the lip-synced dialogue clips.

This is a capability demo, not the film: it shows the three characters speaking their
lines, each beat read as narration-over-portrait then the character answering. The full
film stays manhua; only talking shots are photoreal, because lip sync does not survive
the illustrated style (see scripts/manhua/README.md).

    python3 scripts/manhua/build_talking_sample.py --topic court_files_xue_wang_demo
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
W, H, FPS = 1920, 1080, 25
# Portraits are tall; a blurred, darkened copy fills the sides so the frame reads as a
# deliberate composition rather than a letterboxed still.
FILL = (f"[0:v]scale={W}:-2,boxblur=28:2,crop={W}:{H},eq=brightness=-0.16:saturation=0.5[bg];"
        f"[0:v]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0,setsar=1,format=yuv420p")


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"ffmpeg failed:\n  {' '.join(cmd[:12])} ...\n{p.stderr[-1200:]}")


def still(src: Path, dur: float, out: Path, idx: int) -> None:
    """Portrait held under narration, with a slow push so it is not a frozen frame."""
    frames = max(2, int(round(dur * FPS)))
    z = "min(zoom+0.00045,1.14)" if idx % 2 == 0 else \
        "if(lte(zoom,1.0),1.14,max(zoom-0.00045,1.0))"
    vf = (f"scale={W*2}:-2,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
          f"d={frames}:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-loop", "1", "-t", f"{dur}", "-i", str(src), "-vf", vf,
         "-frames:v", str(frames), "-an",
         "-c:v", "libx264", "-crf", "17", "-preset", "medium", str(out)])


def talking(src: Path, out: Path) -> None:
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
         "-filter_complex", FILL, "-r", str(FPS), "-an",
         "-c:v", "libx264", "-crf", "17", "-preset", "medium", str(out)])


def seg_audio(parts: list[tuple[Path | None, float]], out: Path) -> None:
    """One audio segment per beat: silence, narration and dialogue laid end to end."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    chains, labels, n = [], [], 0
    for src, dur in parts:
        if src is None:
            cmd += ["-f", "lavfi", "-t", f"{dur}", "-i", "anullsrc=r=48000:cl=stereo"]
        else:
            cmd += ["-i", str(src)]
        chains.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,"
                      f"apad,atrim=0:{dur},asetpts=PTS-STARTPTS[a{n}]")
        labels.append(f"[a{n}]")
        n += 1
    chains.append(f"{''.join(labels)}concat=n={n}:v=0:a=1[out]")
    run(cmd + ["-filter_complex", ";".join(chains), "-map", "[out]",
               "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(out)])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--beats", default="s08,s15,s16,s21,s23,s33")
    ap.add_argument("--out", default="")
    ns = ap.parse_args()

    root = REPO / "topics" / ns.topic
    bible = json.loads((root / "bible" / "character_bible.json").read_text())
    board = json.loads((root / "script" / "storyboard.json").read_text())
    idx = json.loads((root / "audio" / "lines_index.json").read_text())
    shots = {s["id"]: s for s in board["shots"]}
    portraits = {c["id"]: root / c["portrait"] for c in bible["characters"]}
    vodir, talkdir = root / "audio" / "vo", root / "assets" / "talking"
    work = root / "clips" / "talking_sample"
    work.mkdir(parents=True, exist_ok=True)

    vparts, aparts, k = [], [], 0
    for sid in [b.strip() for b in ns.beats.split(",") if b.strip()]:
        if sid not in shots:
            sys.exit(f"unknown shot {sid}")
        lines = idx.get(sid, [])
        dialogue = [e for e in lines if e["who"] != "narrator"]
        if not dialogue:
            sys.exit(f"{sid} carries no dialogue")
        speaker = dialogue[0]["who"]
        portrait = portraits[speaker]

        for e in lines:
            if e["who"] == "narrator":
                dur = round(0.3 + e["sec"] + 0.45, 2)
                v = work / f"{k:02d}_{sid}_narr.mp4"
                still(portrait, dur, v, k)
                aparts.append([(None, 0.3), (vodir / e["file"], e["sec"]), (None, 0.45)])
            else:
                clip = talkdir / f"{sid}_{e['i']}_{e['who']}.mp4"
                if not clip.exists():
                    sys.exit(f"missing talking clip {clip.name} -- run make_talking.py")
                v = work / f"{k:02d}_{sid}_talk.mp4"
                talking(clip, v)
                dur = float(subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "csv=p=0", str(v)], capture_output=True, text=True).stdout.strip())
                aparts.append([(vodir / e["file"], dur)])
            vparts.append(v)
            print(f"[sample] {sid} {e['who']:8} {dur:4.1f}s", flush=True)
            k += 1
        # a beat of held silence so the lines do not run together
        v = work / f"{k:02d}_{sid}_hold.mp4"
        still(portrait, 0.7, v, k)
        vparts.append(v); aparts.append([(None, 0.7)]); k += 1

    for i, parts in enumerate(aparts):
        seg_audio(parts, work / f"a{i:02d}.wav")

    (work / "v.txt").write_text("".join(f"file '{p.name}'\n" for p in vparts))
    (work / "a.txt").write_text("".join(f"file 'a{i:02d}.wav'\n" for i in range(len(aparts))))
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(work / "v.txt"), "-c", "copy", str(work / "_v.mp4")])
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(work / "a.txt"), "-c", "copy", str(work / "_a.wav")])

    total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", str(work / "_v.mp4")],
                                capture_output=True, text=True).stdout.strip())
    cfg = board.get("audio", {})
    bed = REPO / cfg["beds"][1]["file"]
    mixed = work / "_mix.wav"
    d = cfg.get("duck", {})
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(work / "_a.wav"), "-stream_loop", "-1", "-i", str(bed),
         "-filter_complex",
         f"[1:a]atrim=0:{total},asetpts=PTS-STARTPTS,aresample=48000,"
         f"volume={cfg['beds'][1]['gain_db']}dB,afade=t=in:d=2,"
         f"afade=t=out:st={max(total-3,0):.2f}:d=3[bed];"
         f"[0:a]asplit=2[v1][sc];"
         f"[bed][sc]sidechaincompress=threshold={d.get('threshold',0.03)}:"
         f"ratio={d.get('ratio',12)}:attack={d.get('attack',15)}:"
         f"release={d.get('release',500)}[duck];"
         f"[v1][duck]amix=inputs=2:duration=first:normalize=0,"
         f"loudnorm=I={cfg.get('target_lufs',-16)}:TP=-1.5:LRA=11[out]",
         "-map", "[out]", "-ac", "2", "-ar", "48000", str(mixed)])

    out = Path(ns.out) if ns.out else root / "output" / f"{ns.topic}_talking_sample.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(work / "_v.mp4"), "-i", str(mixed),
         "-vf", f"fade=t=in:st=0:d=0.8,fade=t=out:st={max(total-1.2,0):.2f}:d=1.2",
         "-map", "0:v:0", "-map", "1:a:0", "-shortest",
         "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    print(f"\n[sample] {out.relative_to(REPO)}  ({total:.0f}s)")


if __name__ == "__main__":
    main()
