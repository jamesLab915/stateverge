#!/usr/bin/env python3
"""NYC long-form **daily** pipeline (v1).

One self-contained daily job that:

1. Picks ONE source video (single file, >= 15 min) from ``source_dirs``
   (DJI material library by default; recursive when ``source_recursive``).
2. **Default audio** ``original`` (best quality). Optional ``cleaned`` tries Demucs
   speech removal; on failure or damage risk, falls back to original.
   Also: ``music`` (Suno), ``mix``.
3. Generates a thumbnail (frame grab + title overlay).
4. Uploads to the **StateVerge NYC** long channel as a *scheduled* publish
   (private until ``publishAt``) via ``youtube_upload_direct_nyc.py``.

State lives under ``data/nyc_long_daily/``. LaunchAgent triggers once per day.

Usage::

    .venv/bin/python3 scripts/nyc_auto/nyc_long_daily_build_v1.py --dry-run
    .venv/bin/python3 scripts/nyc_auto/nyc_long_daily_build_v1.py            # real run
    .venv/bin/python3 scripts/nyc_auto/nyc_long_daily_build_v1.py --no-upload  # build only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO = _SCRIPT_DIR.parents[1]
_SRC = _REPO / "src"
for _p in (_SCRIPT_DIR, _SRC):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
DEFAULT_CONFIG = _REPO / "config" / "nyc_long_daily_v1.json"

VIDEO_EXTS = (".mov", ".mp4", ".m4v")
AUDIO_EXTS = (".mp3", ".m4a", ".wav", ".flac", ".aac")


# ----------------------------------------------------------------------------- utils
def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def run(cmd: list[str], *, timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def run_ffmpeg_long(
    cmd: list[str],
    *,
    timeout: int,
    log_path: Path | None = None,
) -> subprocess.CompletedProcess:
    """Run a long ffmpeg job without buffering stdout (avoids hang/bloat).

    Captures stderr to optional log file; kills process group on timeout.
    """
    import os
    import signal

    err_fh = None
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        err_fh = log_path.open("w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=err_fh or subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        _stdout, stderr = proc.communicate(timeout=timeout)
        return subprocess.CompletedProcess(cmd, proc.returncode, "", stderr or "")
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (OSError, ProcessLookupError):
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=30)
        except Exception:
            pass
        raise
    finally:
        if err_fh is not None:
            err_fh.close()


def ffprobe_duration(path: Path) -> float:
    r = run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        timeout=120,
    )
    try:
        return float((r.stdout or "0").strip())
    except ValueError:
        return 0.0


def ffprobe_video_meta(path: Path) -> dict[str, Any]:
    r = run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=r_frame_rate,codec_name,width,height,bit_rate",
            "-show_entries", "format=duration,size",
            "-of", "json", str(path),
        ],
        timeout=120,
    )
    out: dict[str, Any] = {"fps": 0.0, "duration": 0.0, "size": 0, "codec": "", "width": 0, "height": 0}
    try:
        data = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        return out
    st = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    fr = str(st.get("r_frame_rate") or "0/1")
    try:
        a, b = fr.split("/", 1)
        out["fps"] = float(a) / float(b) if float(b) else 0.0
    except ValueError:
        out["fps"] = 0.0
    try:
        out["duration"] = float(fmt.get("duration") or 0)
    except (TypeError, ValueError):
        pass
    try:
        out["size"] = int(fmt.get("size") or 0)
    except (TypeError, ValueError):
        pass
    out["codec"] = str(st.get("codec_name") or "")
    out["width"] = int(st.get("width") or 0)
    out["height"] = int(st.get("height") or 0)
    return out


def load_json(path: Path, default: Any) -> Any:
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    return default


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def _abs(repo: Path, p: str) -> Path:
    pp = Path(p)
    return pp if pp.is_absolute() else (repo / pp)


# ----------------------------------------------------------------------------- source pick
def source_dirs_from_cfg(cfg: dict) -> list[Path]:
    raw = cfg.get("source_dirs")
    if isinstance(raw, list) and raw:
        return [Path(p) for p in raw]
    return [Path(cfg["source_dir"])]


def list_source_videos(dirs: list[Path], *, recursive: bool = False) -> list[Path]:
    out: list[Path] = []
    seen_ino: set[tuple[int, int]] = set()
    for source_dir in dirs:
        if not source_dir.is_dir():
            log(f"WARN: source_dir missing: {source_dir}")
            continue
        candidates = source_dir.rglob("*") if recursive else source_dir.iterdir()
        for f in candidates:
            if not f.is_file():
                continue
            # Skip AppleDouble, incomplete SD writes, proxies, and non-video.
            if f.name.startswith(".") or f.name.startswith("._"):
                continue
            if f.suffix.lower() not in VIDEO_EXTS:
                continue
            try:
                st = f.stat()
                key = (st.st_dev, st.st_ino)
                if key in seen_ino:
                    continue
                seen_ino.add(key)
            except OSError:
                continue
            out.append(f)
    # Prefer timestamp in name; fall back to lexical.
    def _sort_key(p: Path) -> tuple:
        dt = parse_filename_dt(p.name)
        return (dt or datetime.min, p.name)

    return sorted(out, key=_sort_key)


def _source_used(f: Path, used_set: set[str]) -> bool:
    if f.name in used_set or str(f) in used_set:
        return True
    try:
        return str(f.resolve()) in used_set
    except OSError:
        return False


def mark_source_used(used: list[str], source: Path) -> None:
    """Record basename + absolute path (dedupe-safe across source_dirs / hardlinks)."""
    keys = [source.name]
    try:
        keys.append(str(source.resolve()))
    except OSError:
        keys.append(str(source))
    for k in keys:
        if k not in used:
            used.append(k)


def _maybe_long_clean(
    source: Path,
    deliver_dir: Path,
    cfg: dict,
    build_dir: Path,
) -> tuple[list[Any], Path]:
    """Write clean_proposal.json; optionally apply cuts when apply_clean_cuts=true.

    Default is proposal-only so we never silently destroy driving footage.
    """
    lc = cfg.get("long_clean") if isinstance(cfg.get("long_clean"), dict) else {}
    if not lc:
        # fall back to edit_learning_agent config
        try:
            from edit_decision_ledger import load_agent_cfg

            lc = (load_agent_cfg(_REPO).get("long_clean") or {})
        except Exception:
            lc = {}
    if not lc.get("enable_proposal", True):
        return [], source

    scripts = _REPO / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from video_quality.clip_cleaner.detectors import run_auto_detect  # noqa: WPS433
    from video_quality.auto_clip_cleaner import _resolve_ffmpeg  # noqa: WPS433

    ffmpeg = _resolve_ffmpeg()
    cuts: list[Any] = []
    issues: list[Any] = []
    try:
        issues, cuts = run_auto_detect(
            source,
            ffmpeg=ffmpeg,
            duration_sec=float(ffprobe_duration(source) or 0),
            has_audio=True,
        )
    except Exception as exc:
        log(f"  long_clean detect failed: {exc}")
        cuts, issues = [], []

    proposal = {
        "version": "long_clean_proposal_v1",
        "source": str(source),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "apply_clean_cuts": bool(lc.get("apply_clean_cuts")),
        "n_cuts": len(cuts),
        "cuts": cuts,
        "issues": issues[:40],
        "note": "Proposal only unless apply_clean_cuts=true",
    }
    prop_name = str(lc.get("proposal_filename") or "clean_proposal.json")
    prop_path = deliver_dir / prop_name
    prop_path.write_text(json.dumps(proposal, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"  long_clean proposal → {prop_path.name} (cuts={len(cuts)})")

    if not lc.get("apply_clean_cuts"):
        return list(cuts or []), source

    # Apply via auto_clip_cleaner run_job
    try:
        from video_quality.auto_clip_cleaner import run_job  # noqa: WPS433

        report = run_job(
            inp=source,
            auto_detect=True,
            manual_specs=[],
            preview_only=False,
            apply=True,
            job_id=f"long_daily_{source.stem}",
        )
        clean_path = Path(str((report.get("render_dir") or "")) ) / "clean_full.mp4"
        if report.get("status") in ("ok", "applied", "success") or (
            clean_path.is_file() and clean_path.stat().st_size > 1_000_000
        ):
            # locate clean_full in report paths
            for key in ("clean_path", "output_path"):
                cand = Path(str(report.get(key) or ""))
                if cand.is_file():
                    log(f"  long_clean APPLY → {cand}")
                    return list(cuts or []), cand
            # search render_dir
            rd = Path(str(report.get("render_dir") or ""))
            cand = rd / "clean_full.mp4"
            if cand.is_file():
                log(f"  long_clean APPLY → {cand}")
                return list(cuts or []), cand
        log(f"  long_clean apply skipped status={report.get('status')}")
    except Exception as exc:
        log(f"  long_clean apply failed: {exc}")
    return list(cuts or []), source


def _pick_from_value_queue(
    cfg: dict,
    repo: Path,
    used_set: set[str],
    *,
    min_sec: float,
    max_sec: float,
    min_bytes: int,
    prefer_max_fps: float,
    prefer_max_dur: float,
    prefer_max_gb: float,
) -> tuple[Path | None, float]:
    """Prefer ranked queue from driving_value_engine (fail-open → empty)."""
    if not cfg.get("use_driving_value_ranker"):
        return None, 0.0
    qpath = _abs(repo, str(cfg.get("driving_value_queue_path") or "data/driving_value/recommended_long_queue.json"))
    data = load_json(qpath, {})
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        log(f"  value ranker: queue empty/missing ({qpath.name}); fall back legacy")
        return None, 0.0
    for pass_hard in (False, True):
        for it in items:
            path = Path(str(it.get("path") or ""))
            if not path.is_file():
                continue
            if _source_used(path, used_set):
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size < min_bytes:
                continue
            gb = size / (1024 ** 3)
            if (not pass_hard) and gb > prefer_max_gb:
                continue
            meta = ffprobe_video_meta(path)
            dur = float(meta.get("duration") or 0)
            if dur < min_sec or dur > max_sec:
                continue
            fps = float(meta.get("fps") or 0)
            hard = bool(fps and fps > prefer_max_fps)
            if (not pass_hard) and (hard or dur > prefer_max_dur):
                continue
            score = it.get("score")
            log(
                f"  source pick (value_ranker score={score}): {path}  "
                f"dur={dur/60:.1f}min fps≈{fps:.0f} gb={gb:.1f}"
            )
            return path, dur
    return None, 0.0


def pick_source(
    cfg: dict,
    used: list[str],
    skipped: set[str] | None = None,
    *,
    repo: Path | None = None,
) -> tuple[Path | None, float]:
    """Pick next unused source, preferring encode-friendly clips (≤60fps, shorter, smaller)."""
    dirs = source_dirs_from_cfg(cfg)
    if not any(d.is_dir() for d in dirs):
        log(f"ERROR: no usable source_dirs among: {[str(d) for d in dirs]}")
        return None, 0.0
    min_sec = float(cfg.get("min_video_sec", 900))
    max_sec = float(cfg.get("max_video_sec", 7200))
    min_bytes = int(cfg.get("min_video_bytes", 0))
    prefer_max_fps = float(cfg.get("prefer_max_fps", 60))
    prefer_max_dur = float(cfg.get("prefer_max_duration_sec", 2700))
    prefer_max_gb = float(cfg.get("prefer_max_source_gb", 15))
    used_set = set(used) | (skipped or set())
    root = repo or _REPO

    ranked, ranked_dur = _pick_from_value_queue(
        cfg,
        root,
        used_set,
        min_sec=min_sec,
        max_sec=max_sec,
        min_bytes=min_bytes,
        prefer_max_fps=prefer_max_fps,
        prefer_max_dur=prefer_max_dur,
        prefer_max_gb=prefer_max_gb,
    )
    if ranked is not None:
        return ranked, ranked_dur
    if cfg.get("use_driving_value_ranker") and not cfg.get("driving_value_fallback_legacy", True):
        log("ERROR: value ranker enabled but no eligible queue item (fallback disabled)")
        return None, 0.0

    # Two-pass oldest-first: encode-friendly clips first; fall back to hard 120fps only if needed.
    files = list_source_videos(dirs, recursive=bool(cfg.get("source_recursive", False)))
    scanned = 0
    for pass_hard in (False, True):
        for f in files:
            if _source_used(f, used_set):
                continue
            try:
                size = f.stat().st_size
            except OSError:
                continue
            if size < min_bytes:
                continue
            gb = size / (1024 ** 3)
            if (not pass_hard) and gb > prefer_max_gb:
                continue
            meta = ffprobe_video_meta(f)
            scanned += 1
            dur = float(meta.get("duration") or 0)
            if dur < min_sec or dur > max_sec:
                continue
            fps = float(meta.get("fps") or 0)
            hard = bool(fps and fps > prefer_max_fps)
            if (not pass_hard) and (hard or dur > prefer_max_dur):
                continue
            log(
                f"  source pick: {f}  dur={dur/60:.1f}min fps≈{fps:.0f} "
                f"(probed={scanned}; prefer ≤{prefer_max_fps:.0f}fps / ≤{prefer_max_dur/60:.0f}min / ≤{prefer_max_gb:g}GB"
                f"{'; fallback_hard_ok' if pass_hard else ''})"
            )
            return f, dur
    return None, 0.0


# ----------------------------------------------------------------------------- music pick
def _norm_title(name: str) -> str:
    """Strip leading ``NNNN_`` index + extension so Suno A/B variants collapse."""
    stem = Path(name).stem
    stem = re.sub(r"^\d+_", "", stem)
    # piano_meditative_04_1 / _04_2 are two takes of the same piece
    stem = re.sub(r"(_\d{2,3})_[0-9]$", r"\1", stem)
    return stem.strip().lower()


def list_pool_tracks(pool_dir: Path, min_sec: float) -> list[Path]:
    out = []
    if not pool_dir.is_dir():
        return out
    for f in sorted(pool_dir.rglob("*")):
        if not f.is_file() or f.name.startswith("._"):
            continue
        if f.suffix.lower() not in AUDIO_EXTS:
            continue
        if "_stem_" in f.name.lower():
            continue
        out.append(f)
    return out


def _quality_cache_file() -> Path:
    return _REPO / "data" / "nyc_long_daily" / "track_quality.json"


def track_metrics(path: Path) -> dict | None:
    """Click rate (sharp sample jumps / minute) and >4 kHz energy share of a track.

    Cached by path+size+mtime. Returns None if it cannot be analysed, in which
    case callers must not block the track.
    """
    try:
        st = path.stat()
    except OSError:
        return None
    key = f"{path}|{st.st_size}|{int(st.st_mtime)}"
    cf = _quality_cache_file()
    try:
        cache = json.loads(cf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if key in cache:
        return cache[key]
    try:
        import numpy as np

        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-t", "300", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
            capture_output=True, timeout=180,
        ).stdout
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        sr = 16000
        if len(x) < sr * 20:
            return None
        idx = np.where(np.abs(np.diff(x)) > 0.25)[0]
        n, last = 0, -10**9
        for i in idx:
            if i - last > sr * 0.2:
                n += 1
                last = int(i)
        seg = x[: sr * 60]
        spec = np.abs(np.fft.rfft(seg)) ** 2
        freqs = np.fft.rfftfreq(len(seg), 1.0 / sr)
        m = {
            "clicks_per_min": round(n / (len(x) / sr / 60.0), 2),
            "hf_share": round(float(spec[freqs > 4000].sum() / max(spec.sum(), 1e-12)), 5),
        }
    except Exception:
        return None
    cache[key] = m
    try:
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    except OSError:
        pass
    return m


def pool_quality_limits(cfg: dict, tracks: list[Path], rng: random.Random) -> tuple[float, float]:
    """Per-category outlier limits: a track is defective when it is far noisier
    than the typical track of the SAME category (so drum-heavy or crackly genres
    are not rejected wholesale), with sane absolute floors."""
    sample = rng.sample(tracks, min(12, len(tracks)))
    ms = [m for m in (track_metrics(t) for t in sample) if m]
    floor_c = float(cfg.get("music_max_clicks_per_min", 3.0))
    floor_hf = float(cfg.get("music_max_hf_share", 0.005))
    if not ms:
        return floor_c, floor_hf
    med_c = sorted(m["clicks_per_min"] for m in ms)[len(ms) // 2]
    med_hf = sorted(m["hf_share"] for m in ms)[len(ms) // 2]
    return max(floor_c, 4.0 * med_c), max(floor_hf, 5.0 * med_hf)


def pick_category_and_tracks(
    cfg: dict, repo: Path, target_sec: float,
    used_music: dict, cat_cursor: dict, seed: str,
    forced_category: str | None,
) -> tuple[str, list[Path]] | None:
    """Round-robin a single category, then fill target_sec with distinct tracks."""
    pools = cfg["single_type_pools"]
    music_roots = [Path(cfg["music_root"])] + [Path(r) for r in cfg.get("music_root_fallbacks", [])]
    min_track = float(cfg.get("music_min_track_sec", 60))
    crossfade = float(cfg.get("music_crossfade_sec", 2.0))
    rng = random.Random(seed)

    qlimits: dict[str, tuple[float, float]] = {}

    def fill(avail: list[Path]) -> tuple[list[Path], float]:
        rng.shuffle(avail)
        chosen: list[Path] = []
        titles: set[str] = set()
        acc = 0.0
        for t in avail:
            tn = _norm_title(t.name)
            if tn in titles:  # skip Suno A/B variant of same song within one video
                continue
            d = ffprobe_duration(t)
            if d < min_track:
                continue
            lim = qlimits.get("cur")
            if lim:
                m = track_metrics(t)
                if m and (m["clicks_per_min"] > lim[0] or m["hf_share"] > lim[1]):
                    log(f"  skip defective track {t.name}: clicks/min={m['clicks_per_min']} hf={m['hf_share']}"
                        f" (limits {lim[0]:.1f} / {lim[1]:.4f})")
                    continue
            chosen.append(t)
            titles.add(tn)
            acc += d - (crossfade if len(chosen) > 1 else 0.0)
            if acc >= target_sec + 5.0:
                break
        return chosen, acc

    names = [p["name"] for p in pools]
    start = int(cat_cursor.get("index", 0)) % len(pools)
    if forced_category and forced_category in names:
        order = [names.index(forced_category)]
    else:
        order = [(start + i) % len(pools) for i in range(len(pools))]

    for idx in order:
        pool = pools[idx]
        cat = pool["name"]
        pd = Path(pool["dir"])
        # local library first, then fallback roots (e.g. the NAS archive); the
        # same file name in several roots counts once.
        all_tracks: list[Path] = []
        seen_names: set[str] = set()
        for root in music_roots:
            for t in list_pool_tracks(pd if pd.is_absolute() else (root / pd), min_track):
                if t.name not in seen_names:
                    seen_names.add(t.name)
                    all_tracks.append(t)
        if not all_tracks:
            continue

        qlimits["cur"] = pool_quality_limits(cfg, all_tracks, rng)
        used_names = set(used_music.get(cat, []))
        avail = [t for t in all_tracks if t.name not in used_names]
        chosen, acc = fill(avail)

        if acc < target_sec:
            # cross-day memory exhausted for this category → fresh cycle from full pool
            used_music[cat] = []
            chosen, acc = fill(list(all_tracks))

        if acc < target_sec:
            log(f"  category {cat}: insufficient distinct tracks ({acc:.0f}s < {target_sec:.0f}s), trying next")
            continue

        cat_cursor["index"] = (idx + 1) % len(pools)  # advance for next day
        return cat, chosen
    return None


# ----------------------------------------------------------------------------- audio build
def build_music_track(
    tracks: list[Path], out_path: Path, target_sec: float, cfg: dict,
) -> bool:
    crossfade = float(cfg.get("music_crossfade_sec", 2.0))
    fade_in = float(cfg.get("music_fade_in_sec", 2.0))
    fade_out = float(cfg.get("music_fade_out_sec", 4.0))
    loud_I = float(cfg.get("music_loudnorm_I", -16))
    abitrate = str(cfg.get("audio_bitrate", "256k"))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []
    for t in tracks:
        inputs += ["-i", str(t)]

    n = len(tracks)
    fc: list[str] = []
    # normalize each input to stereo 48k
    for i in range(n):
        fc.append(f"[{i}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[a{i}]")
    if n == 1:
        chain_label = "a0"
    else:
        prev = "a0"
        for i in range(1, n):
            out_lbl = f"x{i}"
            fc.append(f"[{prev}][a{i}]acrossfade=d={crossfade}:c1=tri:c2=tri[{out_lbl}]")
            prev = out_lbl
        chain_label = prev
    # trim to target, fade in/out, loudnorm
    end_fade_start = max(0.0, target_sec - fade_out)
    fc.append(
        f"[{chain_label}]atrim=0:{target_sec:.3f},asetpts=N/SR/TB,"
        f"afade=t=in:st=0:d={fade_in},afade=t=out:st={end_fade_start:.3f}:d={fade_out},"
        f"loudnorm=I={loud_I}:TP=-1.5:LRA=11[out]"
    )
    filtergraph = ";".join(fc)

    cmd = (
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        + inputs
        + ["-filter_complex", filtergraph, "-map", "[out]",
           "-c:a", "aac", "-b:a", abitrate, "-ar", "48000", str(out_path)]
    )
    log(f"  building music: {n} tracks -> {out_path.name} ({target_sec:.0f}s)")
    ff_log = out_path.with_suffix(".ffmpeg.log")
    try:
        r = run_ffmpeg_long(cmd, timeout=3600, log_path=ff_log)
    except subprocess.TimeoutExpired:
        log(f"  ERROR ffmpeg music build timed out (see {ff_log})")
        return False
    if r.returncode != 0:
        err_tail = ""
        try:
            err_tail = ff_log.read_text(encoding="utf-8", errors="replace")[-800:]
        except OSError:
            err_tail = (r.stderr or "")[-800:]
        log(f"  ERROR ffmpeg music build failed: {err_tail}")
        return False
    try:
        ff_log.unlink(missing_ok=True)
    except OSError:
        pass
    return out_path.is_file() and out_path.stat().st_size > 0


def mux_video_music(video: Path, music: Path, out_path: Path, cfg: dict) -> bool:
    reencode = bool(cfg.get("reencode_video", False))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    timeout = int(cfg.get("mux_timeout_sec", 14400))
    target_fps = int(cfg.get("fps") or 30)
    vcodec: list[str]
    vf_args: list[str] = []
    hw: list[str] = []
    if reencode:
        bitrate = str(cfg.get("video_bitrate", "25M"))
        codec = str(cfg.get("video_codec", "h264")).lower()
        # fps filter drops 120→30 before encode (much cheaper than -r alone on 120fps HEVC).
        vf_args = ["-vf", f"fps={target_fps}"]
        if bool(cfg.get("encode_hwaccel", True)):
            hw = ["-hwaccel", "videotoolbox"]
        if cfg.get("encoder") == "vt":
            vt = "hevc_videotoolbox" if codec in ("hevc", "h265") else "h264_videotoolbox"
            vcodec = ["-c:v", vt, "-b:v", bitrate, "-maxrate", bitrate,
                      "-bufsize", bitrate, "-pix_fmt", "yuv420p", "-realtime", "false"]
            if vt == "hevc_videotoolbox":
                vcodec += ["-tag:v", "hvc1"]
        elif codec in ("hevc", "h265"):
            vcodec = ["-c:v", "libx265", "-preset", "medium", "-crf", "22", "-tag:v", "hvc1"]
        else:
            vcodec = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]
    else:
        vcodec = ["-c:v", "copy"]
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *hw,
        "-i", str(video), "-i", str(music),
        "-map", "0:v:0", "-map", "1:a:0",
        *vf_args, *vcodec,
        "-c:a", "aac", "-b:a", str(cfg.get("audio_bitrate", "256k")),
        "-movflags", "+faststart", "-shortest", str(out_path),
    ]
    log(
        f"  muxing -> {out_path.name} (video {'re-encode' if reencode else 'copy'} "
        f"fps={target_fps} bitrate={cfg.get('video_bitrate', '?')}, original audio dropped; "
        f"timeout={timeout}s)"
    )
    return _run_mux(cmd, out_path, timeout)


def mux_video_ambient_mix(
    video: Path,
    music: Path,
    out_path: Path,
    cfg: dict,
    *,
    music_volume: float = 0.2,
) -> bool:
    """Keep original audio dominant; underlay music at ``music_volume`` (e.g. 0.2 = 20%)."""
    reencode = bool(cfg.get("reencode_video", False))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    timeout = int(cfg.get("mux_timeout_sec", 14400))
    target_fps = int(cfg.get("fps") or 30)
    mv = max(0.0, min(1.0, float(music_volume)))
    vcodec: list[str]
    vf_args: list[str] = []
    hw: list[str] = []
    if reencode:
        bitrate = str(cfg.get("video_bitrate", "25M"))
        codec = str(cfg.get("video_codec", "h264")).lower()
        vf_args = ["-vf", f"fps={target_fps}"]
        if bool(cfg.get("encode_hwaccel", True)):
            hw = ["-hwaccel", "videotoolbox"]
        if cfg.get("encoder") == "vt":
            vt = "hevc_videotoolbox" if codec in ("hevc", "h265") else "h264_videotoolbox"
            vcodec = ["-c:v", vt, "-b:v", bitrate, "-maxrate", bitrate,
                      "-bufsize", bitrate, "-pix_fmt", "yuv420p", "-realtime", "false"]
            if vt == "hevc_videotoolbox":
                vcodec += ["-tag:v", "hvc1"]
        elif codec in ("hevc", "h265"):
            vcodec = ["-c:v", "libx265", "-preset", "medium", "-crf", "22", "-tag:v", "hvc1"]
        else:
            vcodec = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]
    else:
        vcodec = ["-c:v", "copy"]
    # normalize=0 so volume= weights are absolute (otherwise amix divides by input count).
    afilter = (
        f"[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume=1.0[oa];"
        f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={mv:.4f}[ma];"
        f"[oa][ma]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *hw,
        "-i", str(video), "-i", str(music),
        "-filter_complex", afilter,
        "-map", "0:v:0", "-map", "[aout]",
        *vf_args, *vcodec,
        "-c:a", "aac", "-b:a", str(cfg.get("audio_bitrate", "256k")),
        "-movflags", "+faststart", "-shortest", str(out_path),
    ]
    log(
        f"  muxing -> {out_path.name} (video {'re-encode' if reencode else 'copy'} "
        f"fps={target_fps}, original+music mix music={mv:.0%}; timeout={timeout}s)"
    )
    return _run_mux(cmd, out_path, timeout)


def _video_encode_args(cfg: dict, target_fps: int) -> tuple[list[str], list[str], list[str]]:
    """Return (hw, vf_args, vcodec) for reencode/copy path."""
    reencode = bool(cfg.get("reencode_video", False))
    vf_args: list[str] = []
    hw: list[str] = []
    if not reencode:
        return [], [], ["-c:v", "copy"]
    bitrate = str(cfg.get("video_bitrate", "25M"))
    codec = str(cfg.get("video_codec", "h264")).lower()
    vf_args = ["-vf", f"fps={target_fps}"]
    if bool(cfg.get("encode_hwaccel", True)):
        hw = ["-hwaccel", "videotoolbox"]
    if cfg.get("encoder") == "vt":
        vt = "hevc_videotoolbox" if codec in ("hevc", "h265") else "h264_videotoolbox"
        vcodec = ["-c:v", vt, "-b:v", bitrate, "-maxrate", bitrate,
                  "-bufsize", bitrate, "-pix_fmt", "yuv420p", "-realtime", "false"]
        if vt == "hevc_videotoolbox":
            vcodec += ["-tag:v", "hvc1"]
    elif codec in ("hevc", "h265"):
        vcodec = ["-c:v", "libx265", "-preset", "medium", "-crf", "22", "-tag:v", "hvc1"]
    else:
        vcodec = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]
    return hw, vf_args, vcodec


def mux_video_keep_original_audio(video: Path, out_path: Path, cfg: dict) -> bool:
    """Re-encode video (optional) but keep the source audio track only."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    timeout = int(cfg.get("mux_timeout_sec", 14400))
    target_fps = int(cfg.get("fps") or 30)
    hw, vf_args, vcodec = _video_encode_args(cfg, target_fps)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *hw,
        "-i", str(video),
        "-map", "0:v:0", "-map", "0:a:0?",
        *vf_args, *vcodec,
        "-c:a", "aac", "-b:a", str(cfg.get("audio_bitrate", "256k")),
        "-movflags", "+faststart", str(out_path),
    ]
    log(
        f"  muxing -> {out_path.name} (video {'re-encode' if cfg.get('reencode_video') else 'copy'} "
        f"fps={target_fps}, KEEP original audio only; timeout={timeout}s)"
    )
    return _run_mux(cmd, out_path, timeout)


def mux_video_external_audio(video: Path, audio: Path, out_path: Path, cfg: dict) -> bool:
    """Re-encode video (optional) and replace audio with an external bed (cleaned ambience).

    Bed is assumed already loudnorm'd — only light aformat here (avoid double loudnorm).
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    timeout = int(cfg.get("mux_timeout_sec", 14400))
    target_fps = int(cfg.get("fps") or 30)
    hw, vf_args, vcodec = _video_encode_args(cfg, target_fps)
    # If bed is already processed m4a/wav from separator, skip second loudnorm.
    already = audio.suffix.lower() in {".m4a", ".aac", ".wav"} and "cleaned" in audio.name.lower()
    if already:
        afilter = "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[aout]"
    else:
        loud_i = float(cfg.get("cleaned_loudnorm_I", cfg.get("music_loudnorm_I", -18)))
        afilter = (
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"loudnorm=I={loud_i}:TP=-1.5:LRA=11[aout]"
        )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *hw,
        "-i", str(video), "-i", str(audio),
        "-filter_complex", afilter,
        "-map", "0:v:0", "-map", "[aout]",
        *vf_args, *vcodec,
        "-c:a", "aac", "-b:a", str(cfg.get("audio_bitrate", "256k")),
        "-movflags", "+faststart", "-shortest", str(out_path),
    ]
    log(
        f"  muxing -> {out_path.name} (video {'re-encode' if cfg.get('reencode_video') else 'copy'} "
        f"fps={target_fps}, CLEANED ambience audio; timeout={timeout}s)"
    )
    return _run_mux(cmd, out_path, timeout)


def _find_demucs_stem(out_parent: Path, model: str, track_stem: str, stem_name: str) -> Path | None:
    direct = out_parent / model / track_stem / f"{stem_name}.wav"
    if direct.is_file() and direct.stat().st_size > 1024:
        return direct
    try:
        for p in out_parent.rglob(f"{stem_name}.wav"):
            if "debug" in {x.lower() for x in p.parts}:
                continue
            if p.is_file() and p.stat().st_size > 1024:
                return p
    except OSError:
        pass
    return None


def _mix_stems_ffmpeg(
    stems: dict[str, Path],
    out_wav: Path,
    *,
    weights: dict[str, float],
    timeout: int,
) -> bool:
    """Mix named stem wavs by weight into one stereo wav."""
    inputs: list[str] = []
    labels: list[str] = []
    filters: list[str] = []
    for i, (name, path) in enumerate(stems.items()):
        if name not in weights or not path.is_file():
            continue
        w = float(weights[name])
        if w <= 0:
            continue
        inputs += ["-i", str(path)]
        lab = f"s{i}"
        filters.append(
            f"[{len(labels)}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"volume={w:.4f}[{lab}]"
        )
        labels.append(f"[{lab}]")
    if len(labels) < 1:
        return False
    if len(labels) == 1:
        # single stem already volume-scaled
        fc = filters[0].rsplit("[", 1)[0] + "[aout]"
    else:
        fc = ";".join(filters) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0[aout]"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", fc,
        "-map", "[aout]",
        str(out_wav),
    ]
    r = run(cmd, timeout=timeout)
    return r.returncode == 0 and out_wav.is_file() and out_wav.stat().st_size > 1024


def separate_cleaned_ambience(video: Path, work_dir: Path, cfg: dict) -> Path | None:
    """Clean original audio for publish without destroying city/road ambience.

    Modes (``cleaned_mode``):
      - ``no_vocals`` (default): Demucs two-stem → keep ``no_vocals`` (speech out, ambience in).
      - ``gentle``: 4-stem blend weighted toward ``other`` but keeps some drums/bass body.
      - ``other``: 4-stem ``other`` only (aggressive; often hollow on driving footage).

    Fails closed (returns None) so ``audio_mode=cleaned`` never publishes raw by accident.
    """
    from utils.demucs_run import (  # type: ignore[import-not-found]
        clamp_demucs_segment,
        demucs_executable,
        demucs_fallback_segments,
        effective_demucs_segment_request,
        run_demucs_long_audio,
    )

    work_dir.mkdir(parents=True, exist_ok=True)
    wav_in = work_dir / "original.wav"
    demucs_out = work_dir / "demucs"
    demucs_out.mkdir(parents=True, exist_ok=True)
    log_file = work_dir / "demucs_full.log"

    extract_timeout = int(cfg.get("audio_extract_timeout_sec", 3600))
    log(f"  extracting audio -> {wav_in.name}")
    er = run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video),
            "-vn", "-ac", "2", "-ar", "44100",
            str(wav_in),
        ],
        timeout=extract_timeout,
    )
    if er.returncode != 0 or not wav_in.is_file() or wav_in.stat().st_size < 1024:
        log(f"  ERROR: audio extract failed rc={er.returncode}")
        return None

    model = str(cfg.get("demucs_model") or "htdemucs")
    device = str(cfg.get("demucs_device") or "cpu")
    shifts = int(cfg.get("demucs_shifts") or 0)
    timeout_sec = float(cfg.get("demucs_timeout_sec") or 14400)
    mode = str(cfg.get("cleaned_mode") or "no_vocals").strip().lower()
    if mode in ("ambience_only", "aggressive"):
        mode = "other"
    seg_req = effective_demucs_segment_request(model, cfg.get("demucs_segment"))
    seg_primary, clamp_warns = clamp_demucs_segment(model, seg_req)
    for w in clamp_warns:
        log(f"  demucs warn: {w}")

    demucs_exe = os.environ.get("DEMUCS_BIN") or ""
    if not demucs_exe:
        for cand in (
            _REPO / ".venv_audio" / "bin" / "demucs",
            _REPO / ".venv" / "bin" / "demucs",
            Path(shutil.which("demucs") or ""),
        ):
            if cand and Path(cand).is_file():
                demucs_exe = str(cand)
                break
    if not demucs_exe:
        demucs_exe = demucs_executable()

    # Default / quality path: two-stem vocals removal only.
    use_two_stems = mode in ("no_vocals", "vocals", "default", "")
    two_stems: str | None = "vocals" if use_two_stems else None
    log(
        f"  demucs mode={mode} model={model}/{device} "
        f"two_stems={two_stems!r}; timeout={timeout_sec:.0f}s"
    )
    ok, info = run_demucs_long_audio(
        demucs_exe=demucs_exe,
        wav_in=wav_in,
        out_parent=demucs_out,
        model=model,
        device=device,
        segment_requested=int(seg_req),
        segment_primary=int(seg_primary),
        shifts=shifts,
        timeout_sec=timeout_sec,
        dry_run=False,
        log_file=log_file,
        fallback_segments=demucs_fallback_segments(model),
        two_stems=two_stems,
    )
    if not ok:
        log(f"  ERROR: demucs failed rc={info.get('demucs_returncode')} log={log_file}")
        return None

    track = wav_in.stem
    stem: Path | None = None
    if mode == "gentle":
        drums = _find_demucs_stem(demucs_out, model, track, "drums")
        bass = _find_demucs_stem(demucs_out, model, track, "bass")
        other = _find_demucs_stem(demucs_out, model, track, "other")
        if other and (drums or bass):
            mix_path = work_dir / "gentle_mix.wav"
            weights = {"other": 0.70, "drums": 0.18, "bass": 0.12}
            stem_map = {k: p for k, p in (("other", other), ("drums", drums), ("bass", bass)) if p}
            if _mix_stems_ffmpeg(stem_map, mix_path, weights=weights, timeout=extract_timeout):
                stem = mix_path
                log("  gentle blend: other70 + drums18 + bass12 (vocals dropped)")
        if stem is None:
            log("  WARN: gentle blend unavailable; falling back to no_vocals/other")
            stem = other or _find_demucs_stem(demucs_out, model, track, "no_vocals")
    elif mode == "other":
        stem = _find_demucs_stem(demucs_out, model, track, "other")
        if stem is None and cfg.get("cleaned_allow_no_vocals_fallback", True):
            log("  WARN: other.wav missing; falling back to no_vocals")
            stem = _find_demucs_stem(demucs_out, model, track, "no_vocals")
    else:
        stem = _find_demucs_stem(demucs_out, model, track, "no_vocals")
        if stem is None:
            # 4-stem run leftover: reconstruct accompaniment
            other = _find_demucs_stem(demucs_out, model, track, "other")
            drums = _find_demucs_stem(demucs_out, model, track, "drums")
            bass = _find_demucs_stem(demucs_out, model, track, "bass")
            if other or drums or bass:
                mix_path = work_dir / "no_vocals_recon.wav"
                stem_map = {k: p for k, p in (("other", other), ("drums", drums), ("bass", bass)) if p}
                if _mix_stems_ffmpeg(
                    stem_map, mix_path,
                    weights={k: 1.0 for k in stem_map},
                    timeout=extract_timeout,
                ):
                    stem = mix_path

    if stem is None:
        log(f"  ERROR: cleaned stem not found under {demucs_out} (mode={mode})")
        return None

    # Single loudnorm pass + mild highpass (rumble only). Do NOT loudnorm again at mux.
    bed = work_dir / "cleaned_ambience.m4a"
    loud_i = float(cfg.get("cleaned_loudnorm_I", -18))
    hp = float(cfg.get("cleaned_highpass_hz") or 0)
    af_parts: list[str] = []
    if hp > 0:
        af_parts.append(f"highpass=f={hp:.0f}")
    af_parts.append(f"loudnorm=I={loud_i}:TP=-1.5:LRA=11")
    af = ",".join(af_parts)
    nr = run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(stem),
            "-af", af,
            "-c:a", "aac", "-b:a", str(cfg.get("audio_bitrate", "256k")),
            "-ar", "48000", "-ac", "2",
            str(bed),
        ],
        timeout=extract_timeout,
    )
    if nr.returncode != 0 or not bed.is_file():
        log("  WARN: bed encode failed; using raw stem wav")
        return stem
    log(f"  cleaned ambience ready ({mode}): {bed.name} ({bed.stat().st_size/1e6:.1f} MB)")
    return bed


def _run_mux(cmd: list[str], out_path: Path, timeout: int) -> bool:
    ff_log = out_path.with_suffix(".ffmpeg.log")
    try:
        r = run_ffmpeg_long(cmd, timeout=timeout, log_path=ff_log)
    except subprocess.TimeoutExpired:
        log(f"  ERROR ffmpeg mux timed out after {timeout}s (see {ff_log})")
        try:
            if out_path.is_file():
                out_path.unlink()
        except OSError:
            pass
        return False
    if r.returncode != 0:
        err_tail = ""
        try:
            err_tail = ff_log.read_text(encoding="utf-8", errors="replace")[-800:]
        except OSError:
            err_tail = (r.stderr or "")[-800:]
        log(f"  ERROR ffmpeg mux failed: {err_tail}")
        return False
    ok = out_path.is_file() and out_path.stat().st_size > 0
    if ok:
        try:
            ff_log.unlink(missing_ok=True)
        except OSError:
            pass
    return ok


# ----------------------------------------------------------------------------- thumbnail
def time_of_day(hour: int) -> tuple[str, str]:
    if 5 <= hour < 11:
        return "Morning", "清晨"
    if 11 <= hour < 16:
        return "Daytime", "白天"
    if 16 <= hour < 20:
        return "Evening", "黄昏"
    return "Night", "夜晚"


def parse_filename_dt(name: str) -> datetime | None:
    # Catalogued: 2026_07_28_20_10_28_...
    m = re.match(r"(\d{4})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\d{2})", name)
    if m:
        try:
            return datetime(*(int(x) for x in m.groups()))
        except ValueError:
            return None
    # DJI OSMO: DJI_20260728201028_0011_D.MP4
    m = re.search(r"DJI_(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", name, re.I)
    if m:
        try:
            return datetime(*(int(x) for x in m.groups()))
        except ValueError:
            return None
    return None


def _seo_tod(tod_en: str) -> str:
    """Map internal TOD labels to words people actually search."""
    t = (tod_en or "").strip()
    low = t.lower()
    if low == "daytime":
        return "Afternoon"
    if low in ("evening", "morning", "night"):
        return t[:1].upper() + t[1:].lower() if t else "Night"
    return t or "Night"


def make_thumbnail(
    video: Path,
    out_jpg: Path,
    cat_en: str = "",
    tod_en: str = "",
    *,
    place: str = "",
    title_line: str = "",
) -> bool:
    """Clean, text-free cover: the best-looking frame of the video.

    The channel owner rejected burned-in English overlays ("NYC AFTERNOON ...
    Real Sound . NYC Drive") as low-quality. Several candidate frames across the
    video are scored for sharpness and mid-tone exposure and the winner is saved
    at 1280x720. The text/place arguments are kept only so existing callers
    keep working; they are ignored.
    """
    try:
        from PIL import Image, ImageFilter, ImageStat
    except ImportError:
        log("  WARN: PIL unavailable, skipping thumbnail")
        return False
    dur = ffprobe_duration(video)
    cand_dir = out_jpg.parent / ".thumb_candidates"
    cand_dir.mkdir(parents=True, exist_ok=True)
    best = None
    for k, frac in enumerate((0.12, 0.2, 0.28, 0.36, 0.44, 0.52, 0.6, 0.7, 0.8)):
        f = cand_dir / f"c{k}.jpg"
        r = run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-ss", str(max(1.0, dur * frac)), "-i", str(video), "-frames:v", "1",
             "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
             str(f)],
            timeout=120,
        )
        if r.returncode != 0 or not f.is_file():
            continue
        im = Image.open(f).convert("RGB")
        g = im.convert("L")
        mean = ImageStat.Stat(g).mean[0]
        detail = ImageStat.Stat(g.filter(ImageFilter.FIND_EDGES)).var[0]
        exposure = 1.0 - min(1.0, abs(mean - 115.0) / 115.0)
        score = detail * (0.35 + exposure)
        if best is None or score > best[0]:
            best = (score, im.copy())
        im.close()
    for f in cand_dir.glob("*.jpg"):
        f.unlink(missing_ok=True)
    cand_dir.rmdir()
    if best is None:
        log("  WARN: no usable thumbnail frame")
        return False
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    best[1].save(out_jpg, "JPEG", quality=90)
    log(f"  thumbnail (clean frame, no text) -> {out_jpg.name} ({out_jpg.stat().st_size // 1024} KB)")
    return True


# ----------------------------------------------------------------------------- scheduling
def next_publish_utc(cfg: dict) -> str:
    tz = ZoneInfo(str(cfg.get("timezone", "America/New_York")))
    hh = int(cfg.get("publish_hour_local", 19))
    mm = int(cfg.get("publish_minute_local", 0))
    now = datetime.now(tz)
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now + timedelta(minutes=10):
        target = target + timedelta(days=1)
    return target.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ----------------------------------------------------------------------------- metadata
_PLACE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"times\s*square|时代广场", re.I), "Times Square"),
    (re.compile(r"wall[_\s-]?st.*staten|staten.*wall", re.I), "Wall Street → Staten Island"),
    (re.compile(r"downtown[_\s-]?to[_\s-]?midtown", re.I), "Downtown → Midtown"),
    (re.compile(r"times[_\s-]?square", re.I), "Times Square"),
    (re.compile(r"brooklyn[_\s-]?bridge", re.I), "Brooklyn Bridge"),
    (re.compile(r"verrazzano", re.I), "Verrazzano Bridge"),
    (re.compile(r"hugh[_\s-]?carey|battery[_\s-]?tunnel", re.I), "Hugh Carey Tunnel"),
    (re.compile(r"williamsburg", re.I), "Williamsburg"),
    (re.compile(r"midtown", re.I), "Midtown Manhattan"),
    (re.compile(r"downtown", re.I), "Downtown Manhattan"),
    (re.compile(r"manhattan", re.I), "Manhattan"),
    (re.compile(r"brooklyn", re.I), "Brooklyn"),
    (re.compile(r"queens", re.I), "Queens"),
    (re.compile(r"staten", re.I), "Staten Island"),
    (re.compile(r"ferry", re.I), "NYC Ferry"),
]


def duration_label(sec: float) -> str:
    mins = max(1, int(round(float(sec) / 60.0)))
    if mins >= 110:
        hours = mins / 60.0
        # 1.5 Hour reads better than 90 Min for long ambient search
        if abs(hours - round(hours)) < 0.15:
            return f"{int(round(hours))} Hour"
        return f"{mins} Min"
    if mins >= 55:
        return "1 Hour"
    return f"{mins} Min"


def _blob_for_place(source: Path, route_blurb: str = "") -> str:
    parts = [source.name, source.stem.replace("_", " "), route_blurb or ""]
    # Sidecar route JSON next to catalogued driving clips
    for cand in (
        source.with_name(f"route_{source.stem}.json"),
        source.parent / f"route_{source.stem}.json",
    ):
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                ctx = data.get("context") if isinstance(data, dict) else None
                if isinstance(ctx, dict):
                    parts.append(str(ctx.get("route_en") or ""))
                    parts.append(str(ctx.get("route_zh") or ""))
                    parts.append(str(ctx.get("weather") or ""))
                if isinstance(data, dict):
                    parts.append(str(data.get("route_en") or ""))
            except (OSError, json.JSONDecodeError):
                pass
    # Named route files that reference this video
    try:
        for rf in source.parent.glob("route_*.json"):
            try:
                raw = rf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if source.name in raw or source.stem in raw:
                parts.append(raw[:2000])
                break
    except OSError:
        pass
    return " | ".join(p for p in parts if p)


def extract_place_hint(source: Path, route_blurb: str = "") -> str:
    blob = _blob_for_place(source, route_blurb)
    for pat, label in _PLACE_PATTERNS:
        if pat.search(blob):
            return label
    # route_en like "A → B → C" — keep short
    m = re.search(
        r"Route:\s*([^\n.]{8,70})",
        route_blurb or "",
        re.I,
    )
    if m:
        return m.group(1).strip().rstrip(".")
    m = re.search(
        r"([A-Za-z][A-Za-z0-9 .'/-]{2,40}\s*→\s*[A-Za-z][A-Za-z0-9 .'/-]{2,40})",
        blob,
    )
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()[:56]
    return ""


def detect_rain(source: Path, route_blurb: str = "") -> bool:
    blob = _blob_for_place(source, route_blurb).lower()
    return any(k in blob for k in ("rain", "drizzle", "wet", "小雨", "雨"))


def _pick_title_template(templates: list[str], seed: str) -> str:
    opts = [t for t in templates if isinstance(t, str) and t.strip()]
    if not opts:
        return "POV: Drive Through New York City | Soft Ambient ({dur})"
    idx = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16) % len(opts)
    return opts[idx]


def _title_forbidden_hit(title: str, cfg: dict) -> bool:
    forbid = list(cfg.get("title_forbid_tokens") or [])
    # Align with channel strategy defaults
    forbid += ["1080p", "4K", "4k", "2160p", "RAW", "Vocals Removed", "Cleaned Ambience"]
    low = title.lower()
    for tok in forbid:
        if tok and tok.lower() in low:
            return True
    return False


def compose_click_title(
    cfg: dict,
    *,
    source: Path,
    cat: str,
    tod_en: str,
    duration_sec: float,
    audio_mode: str,
    route_blurb: str = "",
) -> str:
    """YouTube-oriented titles: searchable intent first 40–55 chars, CTR + retention match.

    Pattern: [Relaxing/POV] + [NYC/place] + [tod drive] + [use-case] + (dur)
    Avoid process jargon (vocals removed), resolution spam, dates, bilingual stuffing.
    """
    mode = (audio_mode or "cleaned").strip().lower()
    music = str((cfg.get("title_music_hook") or {}).get(cat) or cfg.get("category_label_en", {}).get(cat) or "Ambient")
    place = extract_place_hint(source, route_blurb)
    rainy = detect_rain(source, route_blurb)
    dur = duration_label(duration_sec)
    tod = _seo_tod(tod_en)
    seed = f"{source.name}|{cat}|{mode}|{dur}|{place}|{int(rainy)}"

    if mode in ("cleaned", "ambience"):
        if rainy:
            pool = list(cfg.get("title_templates_cleaned_rain") or cfg.get("title_templates_cleaned") or [])
        elif place:
            pool = list(cfg.get("title_templates_cleaned_with_place") or cfg.get("title_templates_cleaned") or [])
        else:
            pool = list(cfg.get("title_templates_cleaned") or cfg.get("title_templates_original") or [])
    elif mode == "original":
        if place:
            pool = list(cfg.get("title_templates_original_with_place") or cfg.get("title_templates_original") or [])
        else:
            pool = list(cfg.get("title_templates_original") or [])
    elif mode == "mix":
        pool = list(cfg.get("title_templates_mix") or [])
    elif rainy:
        pool = list(cfg.get("title_templates_rain") or [])
    elif place:
        pool = list(cfg.get("title_templates_with_place") or [])
    else:
        pool = list(cfg.get("title_templates_generic") or [])

    # Filter day-inappropriate night phrasing
    if tod.lower() in ("morning", "afternoon"):
        pool = [
            t for t in pool
            if not re.search(r"\b(After Dark|Night Drive|Night Streets)\b", t)
            or "{tod}" in t  # tod placeholder will become Morning/Afternoon
        ] or pool
        # Still drop hard-coded "Rainy Night" templates in morning unless rainy night
        if not rainy or tod.lower() == "morning":
            pool = [t for t in pool if "Rainy Night" not in t] or pool

    place_fmt = (place or "Manhattan").strip()
    # Keep place short for mobile title head (avoid full A→B→C routes)
    if len(place_fmt) > 28 or "→" in place_fmt:
        place_fmt = place_fmt.split("→")[0].strip()[:28] or "Manhattan"

    tpl = _pick_title_template(pool, seed)
    try:
        title = tpl.format(place=place_fmt, tod=tod, music=music, dur=dur)
    except (KeyError, ValueError):
        if mode in ("cleaned", "ambience", "original"):
            title = f"Relaxing {tod} Drive Through NYC | Real City Sounds ({dur})"
        else:
            title = f"Relaxing {tod} Drive Through NYC | Soft {music} ({dur})"

    title = re.sub(r"\s+", " ", title).strip()
    low = title.lower()
    if not any(k in low for k in ("nyc", "new york", "manhattan", "brooklyn", "queens")):
        title = f"NYC {title}"
    # Strip forbidden tokens if a bad template slipped in
    if _title_forbidden_hit(title, cfg):
        title = re.sub(r"(?i)\b(4k|1080p|2160p|raw|vocals removed|cleaned ambience)\b", "", title)
        title = re.sub(r"\s{2,}", " ", title).strip(" ·|-")
    if len(title) > 100:
        title = title[:97].rstrip(" ·|-") + "…"
    return title


def _past_titles(limit_recent: int = 20) -> tuple[set[str], list[str]]:
    """All titles ever uploaded (lowercased, for exact-duplicate rejection) and
    the most recent NYC ones (shown to the model so it avoids their phrasing)."""
    import csv

    path = _REPO / "data" / "youtube" / "upload_history.csv"
    seen: set[str] = set()
    recent: list[str] = []
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("status") != "success":
                    continue
                t = (row.get("title") or "").strip()
                if not t:
                    continue
                seen.add(t.lower())
                if "#shorts" not in t.lower():
                    recent.append(t)
    except OSError:
        pass
    return seen, recent[-limit_recent:]


def ai_driving_title(
    cfg: dict,
    *,
    route_blurb: str,
    source: Path,
    tod_en: str,
    audio_mode: str,
    duration_sec: float,
    date_str: str,
    must_include: list[str] | None = None,
) -> str:
    """OpenAI-written title through the controlled client (policy/budget/redaction).

    Returns "" on any failure or rejected output so the caller falls back to the
    template title. A title identical to anything already uploaded is rejected,
    since template reuse (780 distinct titles over 3248 uploads) is what this
    replaces.
    """
    try:
        scripts = str(_REPO / "scripts")
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        from ai.ai_client import ai_request
    except Exception:
        return ""

    audio_desc = {
        "original": "original on-location sound kept (street, rain, cabin)",
        "cleaned": "real city ambience, speech removed",
        "ambience": "real city ambience, speech removed",
        "music": "original sound removed, calm piano music only, no talking",
        "mix": "original sound plus soft music",
    }.get((audio_mode or "").lower(), audio_mode)
    seen, recent = _past_titles()
    facts = {
        "route_given_by_owner": route_blurb.strip(),
        "place_hint": extract_place_hint(source, route_blurb),
        "time_of_day": tod_en,
        "audio": audio_desc,
        "duration_minutes": max(1, int(round(duration_sec / 60.0))) if duration_sec else None,
        "filmed_date": date_str,
        "recent_titles_do_not_reuse_phrasing": recent,
    }
    must = [m.strip() for m in (must_include or []) if m and m.strip()]
    if must:
        facts["title_must_include"] = must
    system = (
        "You write YouTube titles for StateVerge NYC, a first-person driving / city-ambience channel. "
        'Return JSON only: {"title": "..."}. '
        "HARD RULE (overrides every style rule below): if title_must_include is given, EVERY item in it "
        "must appear verbatim in the title. Other rules: English; at most 90 characters; "
        "use ONLY the facts provided and never invent streets, landmarks, weather or events; "
        "if route_given_by_owner is non-empty, state that route in plain words (e.g. 'A to B via C'); "
        "end with the duration in parentheses like (18 Min) when duration_minutes is given; "
        "no emoji, no ALL CAPS, no clickbait, no hashtags, never mention 4K/1080p/RAW; "
        "be specific and different from recent_titles_do_not_reuse_phrasing; "
        "if title_must_include is given, the title MUST contain every one of those words/phrases."
    )
    for _ in range(3):
        res = ai_request("driving_video_title", json.dumps(facts, ensure_ascii=False), system_hint=system)
        if not res.get("ok"):
            return ""
        data = res.get("data")
        title = re.sub(r"\s+", " ", str(data.get("title") if isinstance(data, dict) else "")).strip()
        if not title or len(title) > 100 or _title_forbidden_hit(title, cfg):
            continue
        if title.lower() in seen:
            facts["recent_titles_do_not_reuse_phrasing"] = recent + [title]
            continue
        missing = [m for m in must if m.lower() not in title.lower()]
        if missing:
            facts["previous_title_rejected"] = title
            facts["previous_title_was_missing_these_required_terms"] = missing
            continue
        return title
    return ""


def build_metadata(
    cfg: dict,
    cat: str,
    source: Path,
    tracks: list[Path],
    *,
    title_override: str = "",
    route_blurb: str = "",
    audio_mode: str = "music",
    music_mix: float = 0.2,
    duration_sec: float = 0.0,
    title_must_include: list[str] | None = None,
) -> dict[str, str]:
    cat_en = cfg.get("category_label_en", {}).get(cat, cat)
    cat_zh = cfg.get("category_label_zh", {}).get(cat, cat)
    dt = parse_filename_dt(source.name)
    hour = dt.hour if dt else 12
    tod_en, tod_zh = time_of_day(hour)
    date_str = dt.strftime("%Y-%m-%d") if dt else datetime.now().strftime("%Y-%m-%d")
    mode = (audio_mode or "cleaned").strip().lower()
    dur = float(duration_sec) if duration_sec else 0.0

    if title_override.strip():
        title = title_override.strip()[:100]
    else:
        title = ai_driving_title(
            cfg,
            route_blurb=route_blurb,
            source=source,
            tod_en=tod_en,
            audio_mode=mode,
            duration_sec=dur,
            date_str=date_str,
            must_include=title_must_include,
        )
        if not title:
            # Owner rule: titles always come from OpenAI. The template fallback is
            # what produced 780 distinct titles over 3248 uploads, so never use it silently.
            raise RuntimeError(
                "OpenAI title generation failed or was rejected (missing required terms / "
                "duplicate / policy / budget); refusing to fall back to template titles."
            )
        log("TITLE source: openai")

    route_block = f"{route_blurb.strip()}\n\n" if route_blurb.strip() else ""
    track_lines = "\n".join(f"  {i+1:02d}. {_norm_title(t.name).title()}" for i, t in enumerate(tracks))
    place = extract_place_hint(source, route_blurb)

    if mode in ("cleaned", "ambience"):
        desc = (
            f"{route_block}"
            f"4K NYC drive with real city ambience — speech removed, street / rain / cabin sound kept.\n"
            f"\u7ebd\u7ea6 4K \u6cbf\u8def\u9a7e\u9a76\uff0c\u4fdd\u7559\u73b0\u573a\u73af\u5883\u58f0\uff08\u5df2\u53bb\u4eba\u58f0\uff0c\u8def\u566a\u4e0e\u57ce\u5e02\u6c1b\u56f4\u4fdd\u7559\uff09\u3002\n\n"
            f"Filmed {date_str}. Produced by StateVerge.\n\n"
            f"#NYC #NewYork #driving #Uber #ambience #rain #\u7ebd\u7ea6 #\u539f\u58f0"
        )
        tags = ", ".join(cfg.get("tags", [])) + f", real sound, no talking, city ambience, {tod_en}"
        label_en, label_zh = "Real City Sound", "原声"
    elif mode == "original":
        desc = (
            f"{route_block}"
            f"4K NYC drive with original ambient audio (street, rain, cabin).\n"
            f"\u7ebd\u7ea6 4K \u6cbf\u8def\u9a7e\u9a76\uff0c\u4fdd\u7559\u73b0\u573a\u539f\u58f0\uff08\u96e8\u58f0\u3001\u8def\u9762\u3001\u8f66\u5185\uff09\u3002\n\n"
            f"Filmed {date_str}. Produced by StateVerge.\n\n"
            f"#NYC #NewYork #driving #Uber #rain #\u7ebd\u7ea6 #\u539f\u58f0"
        )
        tags = ", ".join(cfg.get("tags", [])) + f", real sound, original audio, {tod_en}"
        label_en, label_zh = "Real Sound", "原声"
    elif mode == "mix":
        pct = int(round(float(music_mix) * 100))
        desc = (
            f"{route_block}"
            f"4K NYC drive — original street/rain/cabin audio with soft {cat_en.lower()} "
            f"music mixed in at ~{pct}%.\n"
            f"\u7ebd\u7ea6 4K \u6cbf\u8def\uff1a\u4fdd\u7559\u73b0\u573a\u539f\u58f0\uff0c\u8f7b\u58f0\u6df7\u5165\u7ea6 {pct}% {cat_zh}\u97f3\u4e50\u3002\n\n"
            f"Music type / \u97f3\u4e50\u7c7b\u578b: {cat_en} ({cat_zh}) @ {pct}%\n"
            f"Tracklist ({len(tracks)}):\n{track_lines}\n\n"
            f"Filmed {date_str}. Music generated with Suno. \u00a9 StateVerge.\n\n"
            f"#NYC #NewYork #driving #Uber #rain #ambient #\u7ebd\u7ea6 #\u539f\u58f0"
        )
        tags = (
            ", ".join(cfg.get("tags", []))
            + f", real sound, soft music, {cat_en}, {tod_en}"
        )
        label_en, label_zh = f"Real Sound + {cat_en}", f"原声+{cat_zh}"
    else:
        desc = (
            f"{route_block}"
            f"Relaxing drive through New York City, paired with {cat_en.lower()} music.\n"
            f"Original engine/street noise removed \u2014 calm music for focus, study, or sleep.\n\n"
            f"\u7ebd\u7ea6\u6cbf\u8def\u9a7e\u9a76\uff0c\u914d\u4e0a{cat_zh}\u97f3\u4e50\u3002\u53bb\u9664\u4e86\u539f\u59cb\u566a\u97f3\uff0c"
            f"\u9002\u5408\u5b66\u4e60\u3001\u4e13\u6ce8\u3001\u653e\u677e\u4e0e\u52a9\u7720\u3002\n\n"
            f"Music type / \u97f3\u4e50\u7c7b\u578b: {cat_en} ({cat_zh})\n"
            f"Tracklist ({len(tracks)}):\n{track_lines}\n\n"
            f"Filmed {date_str}. Music generated with Suno. \u00a9 StateVerge.\n\n"
            f"#NYC #NewYork #relaxing #ambient #studymusic #\u7ebd\u7ea6 #\u653e\u677e"
        )
        tags = ", ".join(cfg.get("tags", [])) + f", {cat_en}, {tod_en}"
        label_en, label_zh = cat_en, cat_zh

    if place:
        tags += f", {place}"
    if route_blurb:
        tags += ", Wall Street, Staten Island, Hugh Carey Tunnel, Verrazzano, Uber, rain"
    return {
        "title": title,
        "description": desc,
        "tags": tags,
        "cat_en": label_en,
        "cat_zh": label_zh,
        "tod_en": tod_en,
        "tod_zh": tod_zh,
    }


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--dry-run", action="store_true", help="Build everything, but upload in dry-run and DON'T mark state.")
    ap.add_argument("--no-upload", action="store_true", help="Build deliverables only, skip upload entirely.")
    ap.add_argument("--privacy", default="", help="Override config privacy: scheduled|public|unlisted|private.")
    ap.add_argument("--category", default="", help="Force a single-type pool name (else round-robin).")
    ap.add_argument("--source", type=Path, default=None, help="Force a specific source video.")
    ap.add_argument("--title", default="", help="Override YouTube title.")
    ap.add_argument("--route-blurb", default="", dest="route_blurb", help="Route paragraph for description.")
    ap.add_argument(
        "--title-must-include",
        default="",
        dest="title_must_include",
        help="Comma-separated words the OpenAI title MUST contain (enforced in code; titles always go through OpenAI).",
    )
    ap.add_argument(
        "--keep-original-audio",
        action="store_true",
        help="Keep RAW source audio (no Demucs). Prefer --audio-mode original|cleaned|mix.",
    )
    ap.add_argument(
        "--audio-mode",
        default="",
        choices=["", "cleaned", "ambience", "music", "original", "mix"],
        help=(
            "original=raw source (default); cleaned=try Demucs speech removal "
            "(falls back to original); music=Suno; mix=source+soft music."
        ),
    )
    ap.add_argument(
        "--music-mix",
        type=float,
        default=0.2,
        help="When --audio-mode mix: music volume 0.0–1.0 (default 0.2 = 20%%).",
    )
    ap.add_argument("--keep-build", action="store_true", help="Keep intermediate build dir.")
    args = ap.parse_args()

    cfg = load_json(args.config, None)
    if not cfg:
        log(f"ERROR: cannot load config {args.config}")
        return 2

    # Default: original audio (best quality). cleaned is optional with fallback.
    default_mode = str(cfg.get("default_audio_mode") or "original").strip().lower()
    if args.keep_original_audio:
        audio_mode = "original"
    elif args.audio_mode:
        audio_mode = args.audio_mode.strip().lower()
    else:
        audio_mode = (
            default_mode
            if default_mode in ("cleaned", "ambience", "music", "original", "mix")
            else "original"
        )
    if audio_mode == "ambience":
        audio_mode = "cleaned"
    music_mix = float(args.music_mix)

    repo = _REPO
    src_state_p = _abs(repo, cfg["source_state_path"])
    mus_state_p = _abs(repo, cfg["music_state_path"])
    cat_state_p = _abs(repo, cfg["category_state_path"])
    fail_state_p = _abs(repo, cfg.get("source_fail_state_path", "data/nyc_long_daily/failed_sources.json"))
    used_sources = load_json(src_state_p, {"used": []}).get("used", [])
    used_music = load_json(mus_state_p, {})
    cat_cursor = load_json(cat_state_p, {"index": 0})
    fail_state = load_json(fail_state_p, {})
    if not isinstance(fail_state, dict):
        fail_state = {}
    skip_after = int(cfg.get("source_fail_skip_after", 1))
    skipped = {name for name, n in fail_state.items() if int(n or 0) >= skip_after}

    seed = datetime.now().strftime("%Y%m%d")

    # 1) source
    if args.source:
        source = args.source.expanduser().resolve()
        if not source.is_file():
            log(f"ERROR: forced source not found: {source}")
            return 2
        dur = ffprobe_duration(source)
    else:
        source, dur = pick_source(cfg, used_sources, skipped=skipped)
    if not source:
        log("No eligible unused source video (>=15min). Nothing to do.")
        return 0
    log(f"SOURCE: {source.name}  ({dur/60:.1f} min)  AUDIO_MODE={audio_mode}")
    pick_score = None
    try:
        from clip_window_ranker import score_path_from_queues

        pick_score = score_path_from_queues(source, repo=repo)
    except Exception:
        pick_score = None

    # 2) music beds only for music/mix modes
    cat = "cleaned" if audio_mode == "cleaned" else ("original" if audio_mode == "original" else "music")
    tracks: list[Path] = []
    music_path: Path | None = None
    if audio_mode in ("music", "mix"):
        picked = pick_category_and_tracks(
            cfg, repo, dur, used_music, cat_cursor, seed,
            args.category.strip() or None,
        )
        if not picked:
            log("ERROR: could not assemble a single-type non-repeating playlist for this duration.")
            return 3
        cat, tracks = picked
        log(f"MUSIC TYPE: {cat}  ({len(tracks)} distinct tracks)"
            + (f"  mix={music_mix:.0%}" if audio_mode == "mix" else ""))
        for t in tracks:
            log(f"    - {t.name}")
    elif audio_mode == "cleaned":
        cm = str(cfg.get("cleaned_mode") or "no_vocals")
        log(f"AUDIO: cleaned ambience (Demucs mode={cm}; preserve city/road sound)")

    # 3) build
    build_dir = Path(cfg["output_dir"]) / f"{seed}_{source.stem}"
    build_dir.mkdir(parents=True, exist_ok=True)
    deliver_dir = Path(cfg["deliverables_dir"]) / f"{seed}_{cat}_{source.stem}"
    deliver_dir.mkdir(parents=True, exist_ok=True)
    final_mp4 = deliver_dir / f"nyc_{seed}_{cat}.mp4"

    # Optional bad-shot clean proposal (default: do not apply cuts)
    clean_cuts: list[Any] = []
    encode_source = source
    try:
        clean_cuts, encode_source = _maybe_long_clean(source, deliver_dir, cfg, build_dir)
    except Exception as exc:
        log(f"WARN: long_clean skipped: {exc}")

    if audio_mode == "cleaned":
        sep_dir = build_dir / "audio_clean"
        bed = separate_cleaned_ambience(encode_source, sep_dir, cfg)
        ok_clean = bool(bed) and mux_video_external_audio(encode_source, bed, final_mp4, cfg)
        if not ok_clean:
            if cfg.get("cleaned_fallback_to_original", True):
                log("WARN: cleaned audio failed/unavailable → fallback to ORIGINAL audio")
                audio_mode = "original"
                cat = "original"
                deliver_dir = Path(cfg["deliverables_dir"]) / f"{seed}_{cat}_{source.stem}"
                deliver_dir.mkdir(parents=True, exist_ok=True)
                final_mp4 = deliver_dir / f"nyc_{seed}_{cat}.mp4"
                if not mux_video_keep_original_audio(encode_source, final_mp4, cfg):
                    fail_state[source.name] = int(fail_state.get(source.name) or 0) + 1
                    save_json(fail_state_p, fail_state)
                    log(f"Recorded source fail count={fail_state[source.name]} for {source.name}.")
                    return 5
            else:
                fail_state[source.name] = int(fail_state.get(source.name) or 0) + 1
                save_json(fail_state_p, fail_state)
                log(f"Recorded source fail count={fail_state[source.name]} for {source.name} (cleaned audio failed).")
                return 5
    elif audio_mode == "original":
        if not mux_video_keep_original_audio(encode_source, final_mp4, cfg):
            fail_state[source.name] = int(fail_state.get(source.name) or 0) + 1
            save_json(fail_state_p, fail_state)
            log(f"Recorded source fail count={fail_state[source.name]} for {source.name}.")
            return 5
    else:
        music_path = build_dir / "music.m4a"
        if not build_music_track(tracks, music_path, dur, cfg):
            return 4
        ok = (
            mux_video_ambient_mix(encode_source, music_path, final_mp4, cfg, music_volume=music_mix)
            if audio_mode == "mix"
            else mux_video_music(encode_source, music_path, final_mp4, cfg)
        )
        if not ok:
            fail_state[source.name] = int(fail_state.get(source.name) or 0) + 1
            save_json(fail_state_p, fail_state)
            log(f"Recorded source fail count={fail_state[source.name]} for {source.name} (skip after {skip_after}).")
            return 5

    meta = build_metadata(
        cfg, cat, source, tracks,
        title_override=args.title,
        title_must_include=[x for x in args.title_must_include.split(",") if x.strip()],
        route_blurb=args.route_blurb,
        audio_mode=audio_mode,
        music_mix=music_mix,
        duration_sec=dur,
    )
    thumb = deliver_dir / "thumbnail.jpg"
    place_hint = extract_place_hint(source, args.route_blurb)
    # Title/route often carry place when filename does not (e.g. 时代广场)
    blob_title = f"{meta.get('title') or ''} {args.route_blurb or ''} {args.title or ''}"
    if not place_hint:
        if "时代广场" in blob_title or re.search(r"times\s*square", blob_title, re.I):
            place_hint = "Times Square"
    has_thumb = make_thumbnail(
        source,
        thumb,
        meta["cat_en"],
        meta["tod_en"],
        place=place_hint,
        title_line=str(meta.get("title") or ""),
    )
    (deliver_dir / "description.txt").write_text(meta["description"], encoding="utf-8")
    (deliver_dir / "metadata.json").write_text(
        json.dumps({
            "source": str(source), "category": cat,
            "audio_mode": audio_mode, "music_mix": music_mix if audio_mode == "mix" else None,
            "tracks": [t.name for t in tracks],
            "title": meta["title"], "tags": meta["tags"],
            "final_mp4": str(final_mp4), "duration_sec": round(dur, 1),
            "audio_policy": (
                f"demucs_{cfg.get('cleaned_mode') or 'no_vocals'}"
                if audio_mode == "cleaned"
                else audio_mode
            ),
        }, indent=2, ensure_ascii=False), encoding="utf-8")

    log(f"FINAL: {final_mp4}  ({final_mp4.stat().st_size/1e9:.2f} GB)")
    log(f"TITLE: {meta['title']}")

    if args.no_upload:
        log("--no-upload: built deliverables, skipping upload + state.")
        return 0

    # 4) upload
    privacy = (args.privacy or cfg.get("privacy") or "scheduled").strip().lower()
    py = _abs(repo, cfg.get("python_bin", ".venv/bin/python3"))
    upload_cmd = [
        str(py), str(_SCRIPT_DIR / "youtube_upload_direct_nyc.py"),
        "--video", str(final_mp4),
        "--title", meta["title"],
        "--description", meta["description"],
        "--tags", meta["tags"],
        "--token", str(_abs(repo, cfg["token_path"])),
    ]
    if privacy == "scheduled":
        publish_at = next_publish_utc(cfg)
        upload_cmd += ["--privacy", "private", "--publish-at", publish_at]
        log(f"PRIVACY=scheduled  PUBLISH AT (UTC): {publish_at}")
    elif privacy == "public":
        upload_cmd += ["--privacy", "public", "--allow-public"]
        log("PRIVACY=public (immediate)")
    else:
        upload_cmd += ["--privacy", privacy if privacy in ("unlisted", "private") else "unlisted"]
        log(f"PRIVACY={privacy}")
    if has_thumb:
        upload_cmd += ["--thumbnail", str(thumb)]
    if args.dry_run:
        upload_cmd.append("--dry-run")

    log("UPLOAD: " + " ".join(upload_cmd[:6]) + " ...")
    r = subprocess.run(upload_cmd, text=True, capture_output=True)
    if r.stdout:
        print(r.stdout, end="" if r.stdout.endswith("\n") else "\n")
    if r.stderr:
        print(r.stderr, end="" if str(r.stderr).endswith("\n") else "\n", file=sys.stderr)
    if r.returncode != 0:
        log(f"ERROR: upload exited {r.returncode}")
        return 6

    video_id = ""
    try:
        from edit_decision_ledger import parse_video_id_from_text, record_pick_cut, update_video_id

        video_id = parse_video_id_from_text((r.stdout or "") + "\n" + (r.stderr or ""))
        did = record_pick_cut(
            channel="nyc_long",
            sku="long_ambient",
            source_path=source,
            cut_start=0.0,
            cut_end=float(dur),
            duration=float(dur),
            pick_score=pick_score,
            clean_cuts=clean_cuts,
            title_template_id=str(meta.get("title") or "")[:80],
            video_id=video_id if not args.dry_run else "",
            extra={
                "audio_mode": audio_mode,
                "final_mp4": str(final_mp4),
                "encode_source": str(encode_source),
            },
            repo=repo,
        )
        if did and video_id and not args.dry_run:
            update_video_id(did, video_id, repo=repo)
            log(f"edit_ledger: decision={did} video_id={video_id}")
        elif did:
            log(f"edit_ledger: decision={did}")
    except Exception as exc:
        log(f"WARN: edit_ledger skipped: {exc}")

    if args.dry_run:
        log("DRY-RUN complete: not marking state as used.")
        if not args.keep_build:
            shutil.rmtree(build_dir, ignore_errors=True)
        return 0

    # 5) persist state
    mark_source_used(used_sources, source)
    save_json(src_state_p, {"used": used_sources})
    if tracks:
        used_music.setdefault(cat, [])
        used_music[cat].extend(t.name for t in tracks)
        save_json(mus_state_p, used_music)
        save_json(cat_state_p, cat_cursor)
        log("State updated (source + music marked used; category cursor advanced).")
    else:
        log("State updated (source marked used; no music state change).")

    if not args.keep_build:
        shutil.rmtree(build_dir, ignore_errors=True)
    log("DONE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
