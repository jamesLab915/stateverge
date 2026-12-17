"""Assemble the EP01 opening test cut (A plan: stills + Ken Burns + VO + music bed).

Reads  assets/generated/fNN.png, audio/voNN.wav
Writes output/ep01_opening_test_40s.mp4
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path("/Users/ziweizhang/StateVerge")
T = ROOT / "topics/sv_theater_ep01_instruction_seven"
GEN, RAW, OUT = T / "assets/generated", T / "assets/raw", T / "output"
MUSIC = ROOT / "assets/envato/music/Ashot Danielyan - Suspense Ambient Piano Tension (WAV).wav"
FPS = 30

# id, seconds, movement: (z_start, z_end, x_drift, y_drift) drift in output-width fractions
SHOTS = [
    # Document shots push in no further than 1.12: the rendered page keeps a
    # 6.25% margin, and past that the push crops the date and the amount - the
    # two things the shot exists to show.
    ("f01", 4.5, (1.00, 1.08,  0.00,  0.00)),   # the K-1, push in
    ("f02", 3.5, (1.02, 1.11,  0.00,  0.00)),   # the last row: yesterday
    ("f03", 4.0, (1.12, 1.02,  0.00,  0.00)),   # pull out to reveal her
    ("f04", 3.5, (1.08, 1.08,  0.05,  0.00)),   # lateral drift across the photo
    ("f05", 4.5, (1.00, 1.09,  0.00,  0.00)),   # law office, push in
    ("f06", 4.0, (1.00, 1.09,  0.00,  0.03)),   # reading down a column
    ("f07", 4.0, (1.03, 1.12,  0.00,  0.00)),   # the circled row
    ("f08", 4.0, (1.00, 1.09,  0.00, -0.05)),   # building, drift up
    ("f09", 4.5, (1.10, 1.10, -0.05,  0.00)),   # empty room, drift left
    ("f10", 3.5, (1.04, 1.18,  0.00,  0.00)),   # the drawer, the phone
]

# narration id -> start time on the master timeline
VO_AT = {"vo01": 0.80, "vo02": 5.00, "vo03": 24.30}

MUSIC_DB = -19.0     # bed sits well under the narration; no ducking needed at this level
TOTAL = sum(s[1] for s in SHOTS)


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(" ".join(cmd[:8]), "...\n", r.stderr[-1500:], file=sys.stderr)
        sys.exit(1)


def kenburns(shot_id: str, dur: float, mv: tuple) -> Path:
    """One still -> one moving clip, with a cold restrained grade baked in."""
    z0, z1, dx, dy = mv
    n = int(dur * FPS)
    out = RAW / f"{shot_id}.mp4"
    # progress term: 'on/(n-1)' ramps 0->1 across the clip
    p = f"(on/{max(n - 1, 1)})"
    z = f"{z0}+({z1}-{z0})*{p}"
    # centre, plus a drift of dx/dy (fraction of the frame) applied over the clip
    x = f"iw/2-(iw/zoom/2)+({dx})*iw*({p}-0.5)"
    y = f"ih/2-(ih/zoom/2)+({dy})*ih*({p}-0.5)"
    vf = (
        "scale=3840:-2,crop=3840:2160,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s=1920x1080:fps={FPS},"
        # cold, desaturated, slightly lifted blacks - indie realism, not thriller teal
        "eq=saturation=0.72:contrast=1.04:brightness=-0.012,"
        "colorbalance=rs=-0.04:gs=-0.01:bs=0.06:rm=-0.02:bm=0.03,"
        "noise=alls=5:allf=t+u,"
        "format=yuv420p"
    )
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1",
         "-i", str(GEN / f"{shot_id}.png"), "-vf", vf, "-t", f"{dur}",
         "-r", str(FPS), "-c:v", "libx264", "-crf", "17", "-preset", "medium",
         "-pix_fmt", "yuv420p", str(out)])
    return out


def main() -> None:
    missing = [s[0] for s in SHOTS if not (GEN / f"{s[0]}.png").is_file()]
    if missing:
        print(f"[assemble] missing frames: {missing}"); sys.exit(2)
    RAW.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)

    for sid, dur, mv in SHOTS:
        print(f"[kenburns] {sid} {dur}s", flush=True)
        kenburns(sid, dur, mv)

    concat = RAW / "concat.txt"
    concat.write_text("".join(f"file '{RAW / (s[0] + '.mp4')}'\n" for s in SHOTS))
    silent = RAW / "video_silent.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
         "-safe", "0", "-i", str(concat),
         "-vf", f"fade=t=in:st=0:d=0.6,fade=t=out:st={TOTAL - 1.2:.2f}:d=1.2",
         "-c:v", "libx264", "-crf", "17", "-preset", "medium",
         "-pix_fmt", "yuv420p", str(silent)])

    # --- audio: music bed + three narration lines placed on the timeline ---
    inputs = ["-i", str(silent), "-i", str(MUSIC)]
    vo_ids = [v for v in VO_AT if (T / f"audio/{v}.wav").is_file()]
    for v in vo_ids:
        inputs += ["-i", str(T / f"audio/{v}.wav")]

    parts = [
        f"[1:a]atrim=0:{TOTAL},asetpts=N/SR/TB,volume={MUSIC_DB}dB,"
        f"afade=t=in:st=0:d=2.5,afade=t=out:st={TOTAL - 3:.2f}:d=3,"
        f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[bed]"
    ]
    mix = ["[bed]"]
    for i, v in enumerate(vo_ids):
        delay = int(VO_AT[v] * 1000)
        parts.append(
            f"[{i + 2}:a]adelay={delay}|{delay},volume=+1.5dB,"
            f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[v{i}]"
        )
        mix.append(f"[v{i}]")
    parts.append(
        "".join(mix) + f"amix=inputs={len(mix)}:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.92,apad,atrim=0:{TOTAL}[aout]"
    )

    final = OUT / "ep01_opening_test_40s.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs,
         "-filter_complex", ";".join(parts),
         "-map", "0:v", "-map", "[aout]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", "-shortest", str(final)])
    print(f"[assemble] wrote {final}")


if __name__ == "__main__":
    main()
