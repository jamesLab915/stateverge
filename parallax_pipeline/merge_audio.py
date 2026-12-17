"""Step 5: mux the original audio onto the parallax video.

The parallax loop has a fixed duration (DEPTHFLOW_DURATION). The source audio
is extracted and then trimmed (if longer) or looped (if shorter) to match,
then merged. Final output is H.264 video + AAC audio.

Output: OUTPUT_DIR/final_output.mp4 (FINAL_VIDEO)

If the source video has no audio track, the parallax video is encoded as-is.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess


class MergeError(RuntimeError):
    pass


def _check_ffmpeg(cfg: dict) -> None:
    if shutil.which(cfg["FFMPEG_BIN"]) is None:
        raise MergeError(
            f"FFmpeg not found ({cfg['FFMPEG_BIN']!r}). Install it with:\n"
            "    brew install ffmpeg"
        )


def _has_audio_stream(cfg: dict, path: str) -> bool:
    if shutil.which(cfg["FFPROBE_BIN"]) is None:
        # Assume audio present; FFmpeg will simply produce no audio if absent.
        return True
    cmd = [
        cfg["FFPROBE_BIN"],
        "-v", "error",
        "-select_streams", "a",
        "-show_entries", "stream=index",
        "-of", "json",
        path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return False
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return False
    return bool(data.get("streams"))


def _video_duration(cfg: dict, path: str) -> float:
    if shutil.which(cfg["FFPROBE_BIN"]) is None:
        return float(cfg["DEPTHFLOW_DURATION"])
    cmd = [
        cfg["FFPROBE_BIN"],
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float(json.loads(proc.stdout)["format"]["duration"])
    except Exception:
        return float(cfg["DEPTHFLOW_DURATION"])


def _encode_video_only(cfg: dict, parallax_video: str, out_path: str) -> None:
    cmd = [
        cfg["FFMPEG_BIN"], "-hide_banner", "-loglevel", "error", "-y",
        "-i", parallax_video,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-movflags", "+faststart",
        "-an",
        out_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise MergeError(f"FFmpeg encode failed:\n{proc.stderr.strip()}")


def merge_audio(cfg: dict, force: bool = False) -> str:
    """Merge source audio with the parallax video. Returns FINAL_VIDEO path."""
    _check_ffmpeg(cfg)

    parallax_video = cfg["PARALLAX_RAW"]
    if not os.path.isfile(parallax_video):
        raise MergeError(
            f"Parallax video not found: {parallax_video}. Run depthflow_render first."
        )

    out_path = cfg["FINAL_VIDEO"]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    if os.path.isfile(out_path) and not force:
        print(f"[merge] {out_path} already exists -- skip (--force to redo).")
        return out_path

    input_video = cfg.get("INPUT_VIDEO", "")
    if not input_video or not os.path.isfile(input_video):
        raise MergeError(f"INPUT_VIDEO not found: {input_video!r}.")

    target_duration = _video_duration(cfg, parallax_video)

    if not _has_audio_stream(cfg, input_video):
        print("[merge] Source has no audio track -- encoding video only.")
        _encode_video_only(cfg, parallax_video, out_path)
        print(f"[merge] Done -> {out_path}")
        return out_path

    # Loop the audio with -stream_loop (cheap) and trim to the video length with
    # -shortest. -stream_loop only repeats; if audio is longer it's simply cut.
    print(f"[merge] Muxing audio (looped/trimmed to {target_duration:.2f}s)...")
    cmd = [
        cfg["FFMPEG_BIN"], "-hide_banner", "-loglevel", "error", "-y",
        "-i", parallax_video,
        "-stream_loop", "-1", "-i", input_video,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{target_duration:.3f}",
        "-shortest",
        "-movflags", "+faststart",
        out_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise MergeError(f"FFmpeg mux failed:\n{proc.stderr.strip()}")

    print(f"[merge] Done -> {out_path}")
    return out_path


if __name__ == "__main__":
    import sys
    from config import ensure_dirs, load_profile, resolve_paths

    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 merge_audio.py <input_video> [profile]")
    _cfg = load_profile(sys.argv[2] if len(sys.argv) > 2 else "anime")
    resolve_paths(_cfg, sys.argv[1])
    ensure_dirs(_cfg)
    merge_audio(_cfg)
