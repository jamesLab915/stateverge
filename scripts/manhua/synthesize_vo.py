"""Synthesize multi-character Chinese audio for a manhua storyboard with local Qwen3-TTS.

Two things this does beyond calling the model:

* Loads the model ONCE and walks every line. The one-shot script in scripts/tts_qwen/
  reloads ~2 GB per call, which is unusable at this line count.
* Normalises each line's pitch to its character's `target_f0`. Raw Qwen3-TTS pitch is
  driven by the *text* far more than by speaker or instruct -- the uncle's seven lines
  came out anywhere between 112 and 289 Hz, which reads as several different men rather
  than one. Normalising per character is what makes a character sound like a person.

Must run under the Qwen TTS venv:
    scripts/tts_qwen/.venv/bin/python scripts/manhua/synthesize_vo.py \
        --topic court_files_xue_wang_demo
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
# asetrate+atempo shifts formants along with pitch, so the allowance is per voice
# (storyboard.voices[*].max_shift_semitones) rather than one global cap.
DEFAULT_SHIFT_ST = 5.0


def median_f0(x: np.ndarray, sr: int, fmin: float = 60, fmax: float = 400) -> float:
    """Autocorrelation pitch over 40 ms frames, median of the voiced ones."""
    x = x / (np.abs(x).max() + 1e-9)
    n, lo, hi = int(0.04 * sr), int(sr / fmax), int(sr / fmin)
    hop, vals = n // 2, []
    for i in range(0, max(0, len(x) - n), hop):
        f = x[i:i + n]
        if np.sqrt((f ** 2).mean()) < 0.04:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi]
        if not len(seg):
            continue
        k = int(np.argmax(seg)) + lo
        if ac[k] / ac[0] > 0.3:
            vals.append(sr / k)
    return float(np.median(vals)) if vals else 0.0


def pitch_shift(src: Path, dst: Path, ratio: float) -> None:
    """Shift pitch by `ratio` and restore the original duration."""
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
         "-af", f"asetrate=44100*{ratio:.5f},atempo={1/ratio:.5f},aresample=44100",
         "-ar", "44100", str(dst)],
        check=True, capture_output=True)


def rebuild_index(root: Path, outdir: Path, jobs: list, fresh: dict) -> dict:
    """Write lines_index.json covering every expected line, not just this run's.

    Merging per shot silently dropped lines: regenerating one character's line replaced
    that shot's whole entry, so the other speakers in that shot vanished from the cut.
    """
    ip = root / "audio" / "lines_index.json"
    old = {}
    if ip.exists():
        for sid, entries in json.loads(ip.read_text()).items():
            for e in entries:
                old[(sid, e["i"])] = e

    full: dict[str, list] = {}
    missing = []
    for sid, i, who, _ in jobs:
        f = outdir / f"{sid}_{i}_{who}.wav"
        if not f.exists():
            missing.append(f.name)
            continue
        prev = old.get((sid, i), {})
        full.setdefault(sid, []).append(fresh.get((sid, i)) or {
            "i": i, "who": who, "file": f.name,
            "sec": round(sf.info(str(f)).duration, 2),
            "f0_raw": prev.get("f0_raw"), "f0_target": prev.get("f0_target"),
            "ratio": prev.get("ratio", 1.0),
        })
    for sid in full:
        full[sid].sort(key=lambda e: e["i"])
    if missing:
        print(f"[vo] WARNING: {len(missing)} expected line file(s) absent: "
              f"{', '.join(missing[:6])}", flush=True)
    ip.write_text(json.dumps(full, ensure_ascii=False, indent=2))
    return full


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--dtype", default="float16", choices=["float16", "float32", "bfloat16"])
    ap.add_argument("--no-normalise", action="store_true",
                    help="skip pitch normalisation (for comparing against raw TTS)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--fit", action="store_true",
                    help="lengthen shots in storyboard.json so their lines fit")
    ns = ap.parse_args()

    root = REPO / "topics" / ns.topic
    board = json.loads((root / "script" / "storyboard.json").read_text())
    voices = {k: v for k, v in board["voices"].items() if not k.startswith("_")}
    outdir = root / "audio" / "vo"
    outdir.mkdir(parents=True, exist_ok=True)

    jobs = []
    for sh in board["shots"]:
        for i, line in enumerate(sh.get("lines") or []):
            if line["text"].strip():
                jobs.append((sh["id"], i, line["who"], line["text"].strip()))
    unknown = {w for _, _, w, _ in jobs} - set(voices)
    if unknown:
        sys.exit(f"no voice cast for: {sorted(unknown)} -- add them to storyboard.voices")

    todo = [j for j in jobs if ns.force or
            not (outdir / f"{j[0]}_{j[1]}_{j[2]}.wav").exists()]
    index: dict[tuple, dict] = {}
    print(f"[vo] lines {len(jobs)} ({len(set(j[2] for j in jobs))} voices)  "
          f"to synthesize {len(todo)}", flush=True)
    if not todo:
        rebuild_index(root, outdir, jobs, index)
        return

    dtype = {"float16": torch.float16, "float32": torch.float32,
             "bfloat16": torch.bfloat16}[ns.dtype]
    print(f"[vo] loading {ns.model} on {ns.device} ...", flush=True)
    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(ns.model, device_map=ns.device, dtype=dtype)
    print(f"[vo] loaded in {time.time() - t0:.0f}s", flush=True)

    raw_tmp = outdir / "_raw.wav"
    for n, (sid, i, who, text) in enumerate(todo, 1):
        v = voices[who]
        t0 = time.time()
        wavs, sr = model.generate_custom_voice(
            text=text, language="Chinese", speaker=v["speaker"],
            instruct=v.get("instruct") or None)
        audio = wavs[0]
        sf.write(str(raw_tmp), audio, sr)

        got = median_f0(np.asarray(audio, dtype=np.float64), sr)
        out = outdir / f"{sid}_{i}_{who}.wav"
        ratio = 1.0
        if not ns.no_normalise and got > 0 and v.get("target_f0"):
            st = v.get("max_shift_semitones", DEFAULT_SHIFT_ST)
            lo, hi = 2 ** (-st / 12), 2 ** (st / 12)
            ratio = float(np.clip(v["target_f0"] / got, lo, hi))
        if abs(ratio - 1.0) > 0.01:
            pitch_shift(raw_tmp, out, ratio)
        else:
            out.write_bytes(raw_tmp.read_bytes())

        dur = sf.info(str(out)).duration
        index[(sid, i)] = {"i": i, "who": who, "file": out.name, "sec": round(dur, 2),
                           "f0_raw": round(got), "f0_target": v.get("target_f0"),
                           "ratio": round(ratio, 3)}
        print(f"[vo] ({n}/{len(todo)}) {sid}.{i} {who:8} {dur:4.1f}s  "
              f"f0 {got:3.0f}->{v.get('target_f0')}  x{ratio:.2f}  \"{text[:18]}\"", flush=True)
    raw_tmp.unlink(missing_ok=True)

    prev = rebuild_index(root, outdir, jobs, index)

    # A shot has to hold its lines plus the gaps between them; the edit decision is the
    # user's, so report rather than silently trimming.
    GAP, LEAD, TAIL = 0.45, 0.35, 0.40
    over = []
    for sh in board["shots"]:
        ls = prev.get(sh["id"])
        if not ls:
            continue
        need = LEAD + sum(e["sec"] for e in ls) + GAP * (len(ls) - 1) + TAIL
        if need > sh["dur"]:
            over.append((sh["id"], need, sh["dur"]))
    if over and ns.fit:
        sp = root / "script" / "storyboard.json"
        live = json.loads(sp.read_text())
        need_by_id = {sid: need for sid, need, _ in over}
        for sh in live["shots"]:
            if sh["id"] in need_by_id:
                sh["dur"] = round(need_by_id[sh["id"]], 1)
        sp.write_text(json.dumps(live, ensure_ascii=False, indent=2))
        tot = sum(s["dur"] for s in live["shots"])
        print(f"\n[vo] --fit lengthened {len(over)} shot(s); runtime now "
              f"{tot:.0f}s ({int(tot//60)}:{int(tot%60):02d})")
    elif over:
        print(f"\n[vo] {len(over)} shot(s) too short for their lines:")
        for sid, need, have in over:
            print(f"     {sid}: needs {need:.1f}s, has {have:.1f}s")
        print("     -> rerun with --fit to lengthen them, or shorten the lines.")
    print(f"\n[vo] index -> {ip.relative_to(REPO)}")


if __name__ == "__main__":
    main()
