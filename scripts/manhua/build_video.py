"""Assemble manhua keyframes + narration into a finished demo cut with FFmpeg.

Stage 1 motion is Ken Burns / 2.5D push on stills -- which is what the format
actually looks like on Chinese platforms. Swap individual shots for Wan I2V clips
later by dropping <shot_id>.mp4 into assets/motion/; this picks those up
automatically in place of the still.

    python3 scripts/manhua/build_video.py --topic court_files_xue_wang_demo
    python3 scripts/manhua/build_video.py --topic court_files_xue_wang_demo --bgm path/to/bed.mp3
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
W, H, FPS = 1920, 1080, 30
# PingFang is not present on every macOS install; fall back through the other
# system CJK faces rather than silently dropping the disclaimer.
CJK_FONT_CANDIDATES = [
    Path("/System/Library/Fonts/PingFang.ttc"),
    Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
    Path("/System/Library/Fonts/STHeiti Medium.ttc"),
    Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
]


def cjk_font() -> Path | None:
    return next((f for f in CJK_FONT_CANDIDATES if f.exists()), None)


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"ffmpeg failed:\n  {' '.join(cmd[:14])} ...\n{p.stderr[-1500:]}")


def probe_dims(src: Path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(src)],
                         capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"ffprobe failed on {src}:\n{out.stderr[-500:]}")
    w, h = out.stdout.strip().split("x")
    return int(w), int(h)


def kenburns_filter(idx: int, frames: int, src_w: int, src_h: int) -> str:
    """Alternating slow moves so 40 consecutive stills don't read as a slideshow.

    zoompan renders at the source aspect scaled to 1920 wide; the result is then
    letterboxed into the 1920x1080 frame. Deriving the height from the source keeps
    a 2.37:1 keyframe from being squashed.
    """
    zp_w = W
    zp_h = max(2, int(round(src_h * W / src_w)) // 2 * 2)
    z_in = "min(zoom+0.00035,1.18)"
    z_out = "if(lte(zoom,1.0),1.18,max(zoom-0.00035,1.0))"
    last = max(frames - 1, 1)
    moves = [
        (z_in,  "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),                  # push in, centred
        (z_out, "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),                  # pull out
        ("1.14", f"(iw-iw/zoom)*on/{last}", "ih/2-(ih/zoom/2)"),          # pan right
        ("1.14", f"(iw-iw/zoom)*(1-on/{last})", "ih/2-(ih/zoom/2)"),      # pan left
        (z_in,  "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*on/{last}"),           # push in, tilt down
    ]
    z, x, y = moves[idx % len(moves)]
    return (
        # upscale first: zoompan samples the *input* frame, so a small source
        # produces visible stepping as zoom creeps.
        f"scale={zp_w * 2}:{zp_h * 2},"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={zp_w}x{zp_h}:fps={FPS},"
        f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,format=yuv420p"
    )


def build_clip(shot: dict, idx: int, src: Path, out: Path, motion: Path | None) -> None:
    frames = max(int(round(shot["dur"] * FPS)), 2)
    if motion and motion.exists():
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(motion),
             "-t", f"{shot['dur']}", "-an",
             "-vf", f"scale={W}:-2,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS},format=yuv420p",
             "-c:v", "libx264", "-crf", "16", "-preset", "medium", str(out)])
        return
    sw, sh = probe_dims(src)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-loop", "1", "-t", f"{shot['dur']}", "-i", str(src),
         "-vf", kenburns_filter(idx, frames, sw, sh), "-frames:v", str(frames),
         "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", str(out)])


def grade_talk(src: Path, out: Path, dur: float) -> None:
    """Letterbox a talking insert to the film's frame and pull it toward the manhua grade.

    The cut from drawing to photograph is the risk in a hybrid piece. Matching the frame
    geometry, desaturating toward the illustrated palette and adding the same grain makes
    it read as one film rather than two spliced together; the short fades soften the seam.
    """
    fade = max(dur - 0.10, 0)
    vf = (f"scale={W}:-2,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS},"
          f"eq=saturation=0.72:contrast=1.07:brightness=-0.015,"
          f"noise=alls=5:allf=t,"
          # wav2lip drops the last partial mel chunk, so its picture ends a few frames
          # before its own audio; hold the final frame rather than let the cut come early
          f"tpad=stop_mode=clone:stop_duration=1,"
          f"fade=t=in:st=0:d=0.10,fade=t=out:st={fade:.2f}:d=0.10,"
          f"format=yuv420p")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
         "-vf", vf, "-frames:v", str(max(1, round(dur * FPS))), "-an",
         "-c:v", "libx264", "-crf", "16", "-preset", "medium", str(out)])


def cut_segment(src: Path, start: float, dur: float, out: Path) -> None:
    # -ss after -i decodes to the exact frame instead of snapping to a keyframe.
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(src), "-ss", f"{start:.3f}",
         "-frames:v", str(max(1, round(dur * FPS))), "-an",
         "-c:v", "libx264", "-crf", "16", "-preset", "medium",
         "-pix_fmt", "yuv420p", str(out)])


def compose_with_inserts(shot: dict, lines: list[dict], manhua: Path, talkdir: Path,
                         work: Path, out: Path, lead: float, gap: float) -> bool:
    """Cut to the photoreal character for the exact span their line occupies.

    The dialogue windows are computed the same way build_shot_audio lays the lines out, so
    picture and track stay locked without any separate sync pass.
    """
    q = lambda v: round(v * FPS) / FPS          # snap to the frame grid
    windows, t = [], lead
    for e in lines:
        if e["who"] != "narrator":
            clip = talkdir / f"{shot['id']}_{e['i']}_{e['who']}.mp4"
            if clip.exists():
                windows.append((q(t), q(e["sec"]), clip))
        t += e["sec"] + gap
    if not windows:
        return False

    parts, cursor, n = [], 0.0, 0
    for start, dur, clip in windows:
        if start - cursor > 0.04:
            seg = work / f"{shot['id']}_m{n}.mp4"
            cut_segment(manhua, cursor, start - cursor, seg)
            parts.append(seg)
        seg = work / f"{shot['id']}_t{n}.mp4"
        grade_talk(clip, seg, dur)
        parts.append(seg)
        cursor = start + dur
        n += 1
    if shot["dur"] - cursor > 0.04:
        seg = work / f"{shot['id']}_m{n}.mp4"
        cut_segment(manhua, cursor, shot["dur"] - cursor, seg)
        parts.append(seg)

    lst = work / f"{shot['id']}_parts.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-c", "copy", str(out)])
    return True


def build_shot_audio(shot: dict, lines: list[dict], vodir: Path, out: Path,
                     lead: float, gap: float) -> None:
    """One audio segment exactly shot['dur'] long, holding that shot's lines in order.

    Hard cuts between shots keep A/V sync exact, so every segment is padded or trimmed to
    the shot length rather than letting narration run over the cut.
    """
    dur = shot["dur"]
    if not lines:
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
             "-t", f"{dur}", "-c:a", "pcm_s16le", str(out)])
        return

    cmd, parts, t = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"], [], lead
    for n, ln in enumerate(lines):
        cmd += ["-i", str(vodir / ln["file"])]
        ms = int(t * 1000)
        parts.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,"
                     f"adelay={ms}|{ms}[l{n}]")
        t += ln["sec"] + gap
    mix = "".join(f"[l{i}]" for i in range(len(lines)))
    fade = max(dur - 0.25, 0)
    parts.append(f"{mix}amix=inputs={len(lines)}:normalize=0[m];"
                 f"[m]apad,atrim=0:{dur},afade=t=out:st={fade:.2f}:d=0.25[out]")
    run(cmd + ["-filter_complex", ";".join(parts), "-map", "[out]",
               "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(out)])


def build_bed(cfg: dict, total: float, work: Path, repo: Path) -> Path | None:
    """Music beds laid on a silent timeline, each looped/trimmed to its own span."""
    beds = cfg.get("beds") or []
    if not beds:
        return None
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=48000:cl=stereo"]
    parts, labels = [], ["[0:a]"]
    for i, b in enumerate(beds, start=1):
        src = repo / b["file"]
        if not src.exists():
            sys.exit(f"bed not found: {src}")
        span = max(0.1, b["to"] - b["from"])
        cmd += ["-stream_loop", "-1", "-i", str(src)]
        ms = int(b["from"] * 1000)
        parts.append(
            f"[{i}:a]atrim=0:{span},asetpts=PTS-STARTPTS,aresample=48000,"
            f"aformat=channel_layouts=stereo,volume={b.get('gain_db', -20)}dB,"
            f"afade=t=in:d=2.5,afade=t=out:st={max(span - 3, 0):.2f}:d=3,"
            f"adelay={ms}|{ms}[b{i}]")
        labels.append(f"[b{i}]")
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,"
                 f"atrim=0:{total}[out]")
    out = work / "_bed.wav"
    run(cmd + ["-filter_complex", ";".join(parts), "-map", "[out]",
               "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(out)])
    return out


def build_sfx(cfg: dict, shots: list[dict], total: float, work: Path,
              repo: Path) -> Path | None:
    """Spot effects placed at absolute timeline positions."""
    spots = cfg.get("sfx") or []
    if not spots:
        return None
    starts, t = {}, 0.0
    for sh in shots:
        starts[sh["id"]] = t
        t += sh["dur"]

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=48000:cl=stereo"]
    parts, labels = [], ["[0:a]"]
    for i, sp in enumerate(spots, start=1):
        src = repo / sp["file"]
        if not src.exists():
            sys.exit(f"sfx not found: {src}")
        if sp["shot"] not in starts:
            sys.exit(f"sfx references unknown shot {sp['shot']}")
        at = starts[sp["shot"]] + sp.get("at", 0.0)
        trim = sp.get("trim", 3.0)
        cmd += ["-i", str(src)]
        ms = int(at * 1000)
        parts.append(
            f"[{i}:a]atrim=0:{trim},asetpts=PTS-STARTPTS,aresample=48000,"
            f"aformat=channel_layouts=stereo,volume={sp.get('gain_db', -10)}dB,"
            f"afade=t=out:st={max(trim - 0.6, 0):.2f}:d=0.6,adelay={ms}|{ms}[s{i}]")
        labels.append(f"[s{i}]")
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,"
                 f"atrim=0:{total}[out]")
    out = work / "_sfx.wav"
    run(cmd + ["-filter_complex", ";".join(parts), "-map", "[out]",
               "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(out)])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--no-disclaimer", action="store_true")
    ap.add_argument("--no-music", action="store_true", help="voices only, for checking the read")
    ap.add_argument("--no-talking", action="store_true",
                    help="keep every shot illustrated; skip the photoreal dialogue inserts")
    ns = ap.parse_args()

    root = REPO / "topics" / ns.topic
    board = json.loads((root / "script" / "storyboard.json").read_text())
    cfg = board.get("audio", {})
    kf = root / "assets" / "keyframes"
    vodir, motion_dir = root / "audio" / "vo", root / "assets" / "motion"
    talkdir = root / "assets" / "talking"
    work = root / "clips"
    work.mkdir(parents=True, exist_ok=True)

    idx_path = root / "audio" / "lines_index.json"
    lines_by_shot = json.loads(idx_path.read_text()) if idx_path.exists() else {}

    missing = [s["id"] for s in board["shots"]
               if not (kf / f"{s['id']}.png").exists()
               and not (motion_dir / f"{s['id']}.mp4").exists()]
    if missing:
        sys.exit(f"missing {len(missing)} keyframe(s): {', '.join(missing)}\n"
                 f"run: python3 scripts/manhua/render_keyframes.py --topic {ns.topic}")

    lead, gap = cfg.get("lead", 0.35), cfg.get("gap", 0.45)
    vlist, alist = [], []
    for i, shot in enumerate(board["shots"]):
        sid = shot["id"]
        vc, ac = work / f"{sid}.mp4", work / f"{sid}.wav"
        ls = lines_by_shot.get(sid, [])
        who = "+".join(dict.fromkeys(l["who"] for l in ls)) or "-"
        build_clip(shot, i, kf / f"{sid}.png", vc, motion_dir / f"{sid}.mp4")
        inserts = ""
        if not ns.no_talking:
            hybrid = work / f"{sid}_hybrid.mp4"
            if compose_with_inserts(shot, ls, vc, talkdir, work, hybrid, lead, gap):
                vc = hybrid
                inserts = "  +talking"
        print(f"[build] {sid}  {shot['dur']:5.1f}s  {len(ls)} line(s)  {who}{inserts}",
              flush=True)
        build_shot_audio(shot, ls, vodir, ac, lead, gap)
        vlist.append(vc)
        alist.append(ac)

    (work / "v.txt").write_text("".join(f"file '{p.name}'\n" for p in vlist))
    (work / "a.txt").write_text("".join(f"file '{p.name}'\n" for p in alist))
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(work / "v.txt"), "-c", "copy", str(work / "_video.mp4")])
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(work / "a.txt"), "-c", "copy", str(work / "_voice.wav")])

    total = sum(s["dur"] for s in board["shots"])
    voice = work / "_voice.wav"
    track = voice

    if not ns.no_music:
        bed = build_bed(cfg, total, work, REPO)
        sfx = build_sfx(cfg, board["shots"], total, work, REPO)
        d = cfg.get("duck", {})
        if bed is not None:
            # Sidechain, not a fixed gain: the bed can sit up in the gaps between lines
            # and still get out of the way under them.
            ducked = work / "_bed_ducked.wav"
            run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                 "-i", str(bed), "-i", str(voice),
                 "-filter_complex",
                 f"[1:a]asplit=1[sc];[0:a][sc]sidechaincompress="
                 f"threshold={d.get('threshold', 0.045)}:ratio={d.get('ratio', 8)}:"
                 f"attack={d.get('attack', 20)}:release={d.get('release', 450)}[out]",
                 "-map", "[out]", "-ac", "2", "-ar", "48000", str(ducked)])
            bed = ducked
        stems = [p for p in (voice, bed, sfx) if p is not None]
        if len(stems) > 1:
            mixed = work / "_mix.wav"
            cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
            for p_ in stems:
                cmd += ["-i", str(p_)]
            inputs = "".join(f"[{i}:a]" for i in range(len(stems)))
            run(cmd + ["-filter_complex",
                       f"{inputs}amix=inputs={len(stems)}:duration=first:normalize=0,"
                       f"loudnorm=I={cfg.get('target_lufs', -16)}:TP=-1.5:LRA=11[out]",
                       "-map", "[out]", "-ac", "2", "-ar", "48000", str(mixed)])
            track = mixed

    vf = ["fade=t=in:st=0:d=1", f"fade=t=out:st={max(total - 1.5, 0):.2f}:d=1.5"]
    if not ns.no_disclaimer:
        font = cjk_font()
        if font:
            raw = board["disclaimer_cn"]
            half = len(raw) // 2
            brk = raw.find("。", half - 12)
            if 0 < brk < len(raw) - 1:
                raw = raw[:brk + 1] + "\n" + raw[brk + 1:]
            txt = raw.replace(":", r"\:").replace("'", "")
            st = total - board["shots"][-1]["dur"] + 0.5
            # A dark box behind it: the last shot is a bright frame and plain white
            # text on it was unreadable.
            vf.insert(0, f"drawtext=fontfile='{font}':text='{txt}':fontcolor=white@0.92:"
                         f"fontsize=26:x=(w-tw)/2:y=h-150:line_spacing=10:"
                         f"box=1:boxcolor=black@0.65:boxborderw=18:"
                         f"enable='between(t,{st:.2f},{total:.2f})'")
        else:
            print("[build] WARNING: no system CJK font found -- disclaimer not burned in",
                  flush=True)

    out = Path(ns.out) if ns.out else root / "output" / f"{ns.topic}_v1.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(work / "_video.mp4"), "-i", str(track),
         "-vf", ",".join(vf), "-map", "0:v:0", "-map", "1:a:0", "-shortest",
         "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    nl = sum(len(v) for v in lines_by_shot.values())
    shown = out.resolve()
    shown = shown.relative_to(REPO) if shown.is_relative_to(REPO) else shown
    print(f"\n[build] {shown}  ({total:.0f}s, {len(board['shots'])} shots, {nl} lines)")


if __name__ == "__main__":
    main()
