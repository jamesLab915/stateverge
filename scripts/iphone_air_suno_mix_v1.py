#!/usr/bin/env python3
"""iPhone/BMD shoot: 10% original + random Suno loop + shoot-metadata burn-in (no device)."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"
EXIFTOOL = shutil.which("exiftool") or "exiftool"

_DEVICE_KEY_RE = re.compile(
    r"(make|model|device|iphone|ipad|apple|lens|camera\.lens|serial|software|encoder|unique)",
    re.I,
)
_FILENAME_TS_RE = re.compile(
    r"(\d{4})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\d{2})"
)
_ARTIST_TAG_RE = re.compile(r"Artist\s*:\s*(.+)", re.M)
_AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".aac"}

# GPS bbox lookup for shoot overlay (specific before broad).
_GPS_BBOXES: tuple[tuple[str, float, float, float, float], ...] = (
    ("Pier 6", 40.6915, 40.6955, -74.0060, -74.0000),
    ("Upper New York Bay", 40.6800, 40.7350, -74.0300, -73.9900),
    ("Times Square", 40.7550, 40.7615, -73.9900, -73.9820),
    ("Financial District", 40.7000, 40.7135, -74.0150, -73.9980),
    ("Brooklyn Bridge / DUMBO", 40.7000, 40.7085, -73.9980, -73.9850),
    ("Midtown Manhattan", 40.7480, 40.7650, -73.9950, -73.9700),
)


def _run(cmd: list[str], *, timeout: float) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return 124 if isinstance(e, subprocess.TimeoutExpired) else 127, str(e)
    return r.returncode, ((r.stderr or "") + "\n" + (r.stdout or ""))[-12000:]


def probe_duration(path: Path) -> float:
    rc, out = _run(
        [
            FFPROBE,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        timeout=60.0,
    )
    if rc != 0:
        return 0.0
    try:
        return max(0.0, float(out.strip().splitlines()[0]))
    except (ValueError, IndexError):
        return 0.0


def ffprobe_json(path: Path) -> dict[str, Any]:
    rc, out = _run(
        [FFPROBE, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        timeout=120.0,
    )
    if rc != 0:
        return {}
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {}


def exiftool_json(path: Path) -> dict[str, str]:
    if not shutil.which("exiftool"):
        return {}
    rc, out = _run([EXIFTOOL, "-j", "-G1", str(path)], timeout=120.0)
    if rc != 0:
        return {}
    try:
        rows = json.loads(out)
        if not rows:
            return {}
        flat: dict[str, str] = {}
        for k, v in rows[0].items():
            if k == "SourceFile":
                continue
            flat[str(k)] = str(v)
        return flat
    except json.JSONDecodeError:
        return {}


def _pick_tag(tags: dict[str, str], *keys: str) -> str:
    lower = {str(k).lower(): str(v) for k, v in tags.items()}
    for key in keys:
        kl = key.lower()
        for k, v in lower.items():
            if kl in k and not _DEVICE_KEY_RE.search(k):
                return v.strip()
    return ""


def _parse_filename_ts(name: str) -> str:
    m = _FILENAME_TS_RE.search(name)
    if not m:
        return ""
    y, mo, d, h, mi, s = m.groups()
    return f"{y}-{mo}-{d} {h}:{mi}:{s}"


def _dms_to_decimal(text: str) -> float | None:
    t = (text or "").strip()
    if not t:
        return None
    m = re.match(r"(\d+(?:\.\d+)?)\s*deg\s*(\d+(?:\.\d+)?)'\s*([\d.]+)\"?\s*([NSEW])", t, re.I)
    if not m:
        try:
            return float(t.replace("°", "").replace(" deg", "").strip())
        except ValueError:
            return None
    deg, mins, secs, hemi = m.groups()
    val = float(deg) + float(mins) / 60.0 + float(secs) / 3600.0
    if hemi.upper() in ("S", "W"):
        val = -val
    return val


def _fmt_coords_cn(lat: float | None, lon: float | None) -> str:
    if lat is None or lon is None:
        return ""
    return f"北{lat:.5f}°, 西{abs(lon):.5f}°"


def _location_from_gps(lat: float | None, lon: float | None) -> str:
    if lat is None or lon is None:
        return ""
    for name, lat_min, lat_max, lon_min, lon_max in _GPS_BBOXES:
        if lat_min <= lat <= lat_max and lon_min <= lon <= lon_max:
            return name
    return ""


def _fmt_shoot_time(raw: str) -> str:
    t = (raw or "").strip()
    if not t:
        return ""
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y:%m:%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            dt = datetime.strptime(t.replace("-0400", "-04:00").replace("-0500", "-05:00"), fmt)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return t[:19].replace("T", " ")


def collect_shoot_metadata(video: Path) -> dict[str, str]:
    probe = ffprobe_json(video)
    fmt_tags = (probe.get("format") or {}).get("tags") or {}
    if not isinstance(fmt_tags, dict):
        fmt_tags = {}
    tags = {str(k): str(v) for k, v in fmt_tags.items() if not _DEVICE_KEY_RE.search(str(k))}
    exif = exiftool_json(video)

    date = _pick_tag(
        tags,
        "com.blackmagic-design.camera.daterecorded",
        "creation_time",
        "com.apple.quicktime.creationdate",
    ) or _pick_tag(exif, "CreateDate", "DateTimeOriginal", "MediaCreateDate")
    if not date:
        date = _parse_filename_ts(video.name)

    lat = _pick_tag(exif, "GPSLatitude") or tags.get("GPSLatitude", "")
    lon = _pick_tag(exif, "GPSLongitude") or tags.get("GPSLongitude", "")
    lat_f = _dms_to_decimal(lat)
    lon_f = _dms_to_decimal(lon)
    coords_cn = _fmt_coords_cn(lat_f, lon_f)
    when = _fmt_shoot_time(date)
    place = _location_from_gps(lat_f, lon_f)

    lines: list[str] = []
    if coords_cn and place:
        lines.append(f"{coords_cn} {place}")
    elif coords_cn:
        lines.append(coords_cn)
    elif place:
        lines.append(place)
    if when:
        lines.append(when)

    if not lines:
        lines = [_parse_filename_ts(video.name) or video.stem]

    return {
        "lines": lines,
        "raw_date": date,
        "shoot_time": when,
        "location_name": place,
        "gps_lat": coords_cn,
        "gps_lon": "",
    }


def _esc_drawtext(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


def build_metadata_vf(lines: list[str]) -> str:
    """Bottom-left overlay: coordinates + place, time."""
    n = min(len(lines), 3)
    box_h = 36 + n * 34
    y_base = 24 + box_h
    parts = [
        "fps=30",
        "format=yuv420p",
        f"drawbox=x=24:y=ih-{y_base}:w=900:h={box_h}:color=black@0.42:t=fill",
    ]
    for i, line in enumerate(lines[:3]):
        txt = _esc_drawtext(line[:100].replace("°", " deg"))
        y = f"h-{y_base - 12 - i * 34}"
        parts.append(
            f"drawtext=text='{txt}':x=36:y={y}:fontsize=24:fontcolor=white@0.95:"
            f"box=0:borderw=0:shadowcolor=black@0.6:shadowx=1:shadowy=1"
        )
    return ",".join(parts)


def read_id3_artist(path: Path) -> str:
    if not shutil.which("exiftool") or path.suffix.lower() not in {".mp3", ".m4a", ".flac"}:
        return ""
    rc, out = _run([EXIFTOOL, "-s", "-Artist", str(path)], timeout=30.0)
    if rc != 0:
        return ""
    m = _ARTIST_TAG_RE.search(out)
    return (m.group(1).strip() if m else "")


def list_instrumental_tracks(root: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(root.glob("suno_music_*.wav")):
        if p.is_file() and not p.name.startswith("._") and p.stat().st_size > 65536:
            out.append(p)
    return out


def list_suno_tracks(
    root: Path,
    *,
    path_token: str | None = None,
    artist_tag: str | None = None,
    artist_exclude: str | None = None,
) -> list[Path]:
    """Pick tracks by ID3 Artist tag and/or path token; optionally exclude artist names."""
    path_needle = (path_token or "").strip().lower()
    tag_needle = (artist_tag or "").strip().lower()
    exclude = (artist_exclude or "").strip().lower()
    out: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in _AUDIO_EXTS or p.stat().st_size <= 65536:
            continue
        blob = str(p).lower()
        if path_needle and path_needle not in blob:
            continue
        artist = read_id3_artist(p).lower()
        if exclude and exclude in artist:
            continue
        if tag_needle:
            if tag_needle in artist:
                out.append(p)
            elif path_needle and path_needle in blob and not artist:
                out.append(p)
            continue
        out.append(p)
    return sorted(out)


def list_fiona_album_tracks(albums_root: Path, *, path_token: str = "fiona_sv") -> list[Path]:
    """Tracks under stateverge_vocal_albums whose path contains ``path_token``."""
    needle = path_token.strip().lower()
    out: list[Path] = []
    if not albums_root.is_dir():
        return out
    for p in albums_root.rglob("*"):
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in _AUDIO_EXTS or p.stat().st_size <= 65536:
            continue
        if needle in str(p).lower():
            out.append(p)
    return sorted(out)


def resolve_music_pool(
    suno_root: Path,
    *,
    albums_root: Path | None,
    path_token: str | None,
    artist_tag: str | None,
    artist_exclude: str | None,
    fallback: str | None,
) -> tuple[list[Path], dict[str, Any]]:
    """Return track pool from vocal albums and/or broader suno tree."""
    meta: dict[str, Any] = {
        "albums_root": str(albums_root) if albums_root else None,
        "path_token": path_token,
        "artist_tag": artist_tag,
        "artist_exclude": artist_exclude,
        "fallback": fallback,
    }
    if albums_root and albums_root.is_dir():
        tracks = list_fiona_album_tracks(albums_root, path_token=path_token or "fiona_sv")
        meta["albums_count"] = len(tracks)
        if tracks:
            meta["pool"] = "vocal_albums"
            return tracks, meta
    tracks = list_suno_tracks(
        suno_root,
        path_token=path_token,
        artist_tag=artist_tag,
        artist_exclude=artist_exclude,
    )
    meta["primary_count"] = len(tracks)
    if tracks:
        meta["pool"] = "suno_root"
        return tracks, meta
    if fallback == "instrumental":
        tracks = list_instrumental_tracks(suno_root)
        meta["instrumental_count"] = len(tracks)
        if tracks:
            meta["pool"] = "instrumental"
            meta["warning"] = "using suno_music_*.wav instrumentals"
            return tracks, meta
    meta["pool"] = "none"
    return [], meta


class UniqueMusicPlanner:
    """Hand out distinct tracks until a target duration is covered (no repeats)."""

    def __init__(self, tracks: list[Path], rng: random.Random) -> None:
        self.pool = tracks[:]
        rng.shuffle(self.pool)
        self.assigned: list[Path] = []

    def take_for_duration(self, need_sec: float) -> list[Path]:
        if need_sec <= 0:
            return []
        picked: list[Path] = []
        total = 0.0
        while total < need_sec:
            if not self.pool:
                raise ValueError(
                    f"not enough unique tracks: need {need_sec:.0f}s, got {total:.0f}s from {len(picked)} songs"
                )
            track = self.pool.pop()
            picked.append(track)
            total += probe_duration(track)
        self.assigned.extend(picked)
        return picked


def build_music_bed(
    tracks: list[Path],
    target_dur: float,
    work_dir: Path,
    *,
    timeout: float,
) -> tuple[Path | None, str]:
    """Concat unique tracks in order, trim to ``target_dur`` seconds."""
    if not tracks or target_dur <= 0:
        return None, "no_tracks"
    work_dir.mkdir(parents=True, exist_ok=True)
    lst = work_dir / "music_bed_list.txt"
    lst.write_text("\n".join(f"file '{p}'" for p in tracks) + "\n", encoding="utf-8")
    out = work_dir / f"music_bed_{os.getpid()}_{len(tracks)}.wav"
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-nostdin",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(lst),
        "-t",
        f"{target_dur:.3f}",
        "-ac",
        "2",
        "-ar",
        "48000",
        str(out),
    ]
    rc, tail = _run(cmd, timeout=timeout)
    if rc != 0 or not out.is_file() or out.stat().st_size <= 4096:
        return None, tail[-2000:]
    return out, "ok"


def parse_trim_map(spec: str) -> dict[int, float]:
    """Parse ``3076=31,3077=120`` into {3076: 31.0, ...}."""
    out: dict[int, float] = {}
    for part in (spec or "").split(","):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        try:
            out[int(k.strip())] = float(v.strip())
        except ValueError:
            continue
    return out


def trim_cap_for_video(video: Path, trim_map: dict[int, float]) -> float | None:
    for img_id, sec in trim_map.items():
        if f"IMG_{img_id}" in video.name:
            return max(0.5, float(sec))
    return None


def concat_clips(clips: list[Path], out: Path, *, timeout: float) -> tuple[bool, str]:
    """Concat with re-encode (avoids AAC -c copy drift)."""
    if not clips:
        return False, "no_clips"
    lst = out.parent / "concat_list.txt"
    lines = [f"file '{p}'" for p in clips]
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    enc_attempts = [
        ["-c:v", "h264_videotoolbox", "-b:v", "35M", "-tag:v", "avc1"],
        ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-tag:v", "avc1"],
    ]
    last = ""
    for enc in enc_attempts:
        cmd = [
            FFMPEG,
            "-hide_banner",
            "-nostdin",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lst),
            *enc,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(out),
        ]
        rc, tail = _run(cmd, timeout=timeout)
        last = tail
        if rc == 0 and out.is_file() and out.stat().st_size > 4096:
            return True, enc[1]
    return False, last[-2000:]


def pick_unique_music(tracks: list[Path], count: int, rng: random.Random) -> list[Path]:
    """Return ``count`` distinct tracks (shuffled sample without replacement)."""
    if not tracks or count <= 0:
        return []
    n = min(int(count), len(tracks))
    pool = tracks[:]
    rng.shuffle(pool)
    return pool[:n]


def render_one(
    video: Path,
    music: Path,
    out: Path,
    *,
    original_volume: float,
    trim_cap: float | None,
    music_tracks: list[Path] | None = None,
    timeout: float,
) -> tuple[bool, dict[str, Any]]:
    meta = collect_shoot_metadata(video)
    dur = probe_duration(video)
    if trim_cap is not None and dur > 0:
        dur = min(dur, trim_cap)
    if dur <= 0:
        return False, {"error": "zero_duration", "meta": meta}

    vf = build_metadata_vf(meta["lines"])
    dur_s = f"{dur:.3f}"
    ov = max(0.0, min(1.0, float(original_volume)))
    fc = (
        f"[0:v]{vf}[vout];"
        f"[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo,volume={ov:.4f}[bed];"
        f"[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=duration={dur_s},asetpts=PTS-STARTPTS[mus];"
        f"[bed][mus]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"{out.stem}._tmp_{os.getpid()}.mp4"
    enc_attempts = [
        ["-c:v", "h264_videotoolbox", "-b:v", "35M", "-tag:v", "avc1"],
        ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-tag:v", "avc1"],
    ]
    report: dict[str, Any] = {
        "input": str(video),
        "output": str(out),
        "music": str(music),
        "music_tracks": [str(p) for p in (music_tracks or [])],
        "music_track_count": len(music_tracks or []),
        "duration_sec": dur,
        "trim_cap_sec": trim_cap,
        "original_volume": ov,
        "metadata_overlay": meta,
    }
    last = ""
    for enc in enc_attempts:
        cmd = [
            FFMPEG,
            "-hide_banner",
            "-nostdin",
            "-y",
            "-fflags",
            "+genpts",
        ]
        if trim_cap is not None:
            cmd.extend(["-t", dur_s])
        cmd.extend(
            [
                "-i",
                str(video),
                "-i",
                str(music),
                "-filter_complex",
                fc,
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                *enc,
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                str(tmp),
            ]
        )
        rc, tail = _run(cmd, timeout=timeout)
        last = tail
        if rc == 0 and tmp.is_file() and tmp.stat().st_size > 4096:
            tmp.replace(out)
            report["encoder"] = enc[1]
            return True, report
    report["error"] = "encode_failed"
    report["stderr_tail"] = last[-3000:]
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    return False, report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input-dir", type=Path, default=Path("/Volumes/SV_CACHE/iphone air"))
    ap.add_argument("--suno-root", type=Path, default=Path("/Volumes/SV_BACKUP/suno"))
    ap.add_argument(
        "--music-albums-root",
        type=Path,
        default=Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"),
        help="Primary music library (default: stateverge_vocal_albums).",
    )
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/Volumes/SV_CACHE/iphone air/deliverables/2026_06_07"),
    )
    ap.add_argument("--img-from", type=int, default=3076)
    ap.add_argument("--img-to", type=int, default=3080)
    ap.add_argument("--original-volume", type=float, default=0.10, help="Original audio linear volume (0.10 = 10 percent).")
    ap.add_argument(
        "--music-path-token",
        default="fiona_sv",
        help="Only pick tracks whose path contains this token (default: fiona_sv).",
    )
    ap.add_argument(
        "--music-artist",
        default=None,
        help="Optional ID3 Artist filter (default: path-only under vocal albums).",
    )
    ap.add_argument(
        "--music-exclude-artist",
        default=None,
        help="Skip tracks whose ID3 Artist contains this token.",
    )
    ap.add_argument(
        "--music-fallback",
        choices=("none", "instrumental"),
        default="none",
        help="If no tracks match, use suno_music_*.wav instrumentals.",
    )
    ap.add_argument(
        "--music-mode",
        choices=("sequential", "loop-one"),
        default="sequential",
        help="sequential: unique songs in order, no repeat across full batch (default).",
    )
    ap.add_argument(
        "--trim-map",
        default="3076=31",
        help="Per-clip duration cap as IMG_id=seconds (e.g. 3076=31).",
    )
    ap.add_argument(
        "--concat-full",
        action="store_true",
        help="After all clips, re-encode concat into 2026_06_07_iphone_air_suno_full.mp4.",
    )
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=14400.0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rng = random.Random(args.seed if args.seed is not None else datetime.now().timestamp())
    inp_dir = args.input_dir.expanduser()
    out_dir = args.output_dir.expanduser()
    suno_root = args.suno_root.expanduser()
    albums_root = args.music_albums_root.expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = out_dir / "_music_beds"

    trim_map = parse_trim_map(args.trim_map)

    videos: list[Path] = []
    for n in range(int(args.img_from), int(args.img_to) + 1):
        hits = sorted(inp_dir.glob(f"*IMG_{n}.MOV")) + sorted(inp_dir.glob(f"*IMG_{n}.mov"))
        if hits:
            videos.append(hits[0])

    tracks, pool_meta = resolve_music_pool(
        suno_root,
        albums_root=albums_root,
        path_token=args.music_path_token,
        artist_tag=args.music_artist,
        artist_exclude=args.music_exclude_artist,
        fallback=args.music_fallback,
    )
    report: dict[str, Any] = {
        "videos": [str(v) for v in videos],
        "suno_root": str(suno_root),
        "music_albums_root": str(albums_root),
        "music_path_token": args.music_path_token,
        "music_artist_filter": args.music_artist,
        "music_exclude_artist": args.music_exclude_artist,
        "music_mode": args.music_mode,
        "music_pool": pool_meta,
        "suno_track_count": len(tracks),
        "trim_map": trim_map,
        "output_dir": str(out_dir),
        "original_volume": args.original_volume,
        "results": [],
    }

    if not videos:
        print(json.dumps({**report, "status": "no_videos"}, indent=2, ensure_ascii=False))
        return 1
    if not tracks:
        print(json.dumps({**report, "status": "no_suno_tracks"}, indent=2, ensure_ascii=False))
        return 1

    clip_plans: list[dict[str, Any]] = []
    if args.music_mode == "sequential":
        planner = UniqueMusicPlanner(tracks, rng)
        for v in videos:
            cap = trim_cap_for_video(v, trim_map)
            dur = probe_duration(v)
            if cap is not None and dur > 0:
                dur = min(dur, cap)
            try:
                picked = planner.take_for_duration(dur)
            except ValueError as e:
                print(json.dumps({**report, "status": "not_enough_unique_tracks", "error": str(e)}, indent=2))
                return 1
            clip_plans.append({"video": v, "tracks": picked, "duration_sec": dur})
        report["music_tracks_assigned"] = [str(p) for p in planner.assigned]
        report["unique_track_count"] = len(planner.assigned)
    else:
        if len(tracks) < len(videos):
            print(json.dumps({**report, "status": "not_enough_unique_tracks", "need": len(videos), "have": len(tracks)}, indent=2))
            return 1
        one_each = pick_unique_music(tracks, len(videos), rng)
        for v, mu in zip(videos, one_each):
            cap = trim_cap_for_video(v, trim_map)
            dur = probe_duration(v)
            if cap is not None and dur > 0:
                dur = min(dur, cap)
            clip_plans.append({"video": v, "tracks": [mu], "duration_sec": dur})
        report["music_tracks_assigned"] = [str(p) for p in one_each]

    if args.dry_run:
        for plan in clip_plans:
            v = plan["video"]
            m = collect_shoot_metadata(v)
            cap = trim_cap_for_video(v, trim_map)
            names = [p.name for p in plan["tracks"]]
            print(v.name, "->", out_dir / f"{v.stem}_suno_mix.mp4", f"| {len(names)} songs")
            if cap:
                print(f"  trim: {cap:.1f}s")
            print("  tracks:", ", ".join(names[:6]) + (" ..." if len(names) > 6 else ""))
            print("  overlay:", m["lines"])
        print(f"total unique songs: {len(report.get('music_tracks_assigned', []))}")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    ok_n = 0
    rendered: list[Path] = []
    for plan in clip_plans:
        v = plan["video"]
        picked: list[Path] = plan["tracks"]
        cap = trim_cap_for_video(v, trim_map)
        dur = float(plan["duration_sec"])
        out = out_dir / f"{v.stem}_suno_mix.mp4"
        print(
            f"+ {v.name}  songs={len(picked)}" + (f"  trim={cap:.1f}s" if cap else ""),
            flush=True,
        )
        bed, bed_err = build_music_bed(picked, dur, work_dir / v.stem, timeout=min(args.timeout, 3600.0))
        if bed is None:
            report["results"].append(
                {
                    "input": str(v),
                    "output": str(out),
                    "status": "failed",
                    "error": "music_bed_failed",
                    "stderr_tail": bed_err,
                    "music_tracks": [str(p) for p in picked],
                }
            )
            continue
        ok, one = render_one(
            v,
            bed,
            out,
            original_volume=args.original_volume,
            trim_cap=cap,
            music_tracks=picked,
            timeout=args.timeout,
        )
        one["status"] = "ok" if ok else "failed"
        report["results"].append(one)
        if ok:
            ok_n += 1
            rendered.append(out)
        try:
            bed.unlink(missing_ok=True)
        except OSError:
            pass

    report["status"] = "complete" if ok_n == len(videos) else "partial"
    rep_path = out_dir / "iphone_air_suno_mix_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.concat_full and ok_n == len(videos) and rendered:
        full_out = out_dir / "2026_06_07_iphone_air_suno_full.mp4"
        print(f"+ concat -> {full_out.name}", flush=True)
        ok_concat, enc_or_err = concat_clips(rendered, full_out, timeout=args.timeout)
        report["concat"] = {
            "output": str(full_out),
            "status": "ok" if ok_concat else "failed",
            "encoder": enc_or_err if ok_concat else None,
            "error": None if ok_concat else enc_or_err,
        }
        rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        if not ok_concat:
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 2

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok_n == len(videos) else 2


if __name__ == "__main__":
    sys.exit(main())
