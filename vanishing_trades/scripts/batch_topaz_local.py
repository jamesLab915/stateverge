#!/usr/bin/env python3
"""本机 Topaz Video 批量超分（自带 ffmpeg + tvai_up 滤镜）。

用法:
  ./scripts/batch_topaz_local.sh --dry-run --max 3
  ./scripts/batch_topaz_local.sh --asset-id 612Magic1958
  ./scripts/batch_topaz_local.sh --ids-file episode_clips.txt
  ./scripts/batch_topaz_local.sh --max-width 480 --max 20

首次使用:
  1. 安装 Topaz Video / Topaz Video AI，登录账号
  2. GUI 调好模型 → Process → Show Export Command → 填入 config/topaz_batch.env
  3. python scripts/batch_topaz_local.sh --dry-run 确认列表
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import settings  # noqa: E402

DEFAULT_ENV = ROOT / "config" / "topaz_batch.env"
STATE_NAME = "batch_state.json"
LOG_DIR = ROOT / "logs"

MAC_APP_NAMES = (
    "Topaz Video AI.app",
    "Topaz Video.app",
)


def _log(msg: str) -> None:
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with (LOG_DIR / "topaz_batch.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        out[key] = val
    return out


def _cfg(name: str, env_map: dict[str, str], default: str = "") -> str:
    return os.environ.get(name, env_map.get(name, default))


def find_topaz_app(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser()
        if p.is_dir():
            return p
        _log(f"警告: TOPAZ_APP 不存在: {p}")
    for base in (Path("/Applications"), Path.home() / "Applications"):
        for name in MAC_APP_NAMES:
            app = base / name
            if app.is_dir():
                return app
    return None


def resolve_topaz_binaries(app: Path) -> tuple[Path, Path]:
    ffmpeg = app / "Contents" / "MacOS" / "ffmpeg"
    models = app / "Contents" / "Resources" / "models"
    if not ffmpeg.is_file():
        raise FileNotFoundError(f"找不到 Topaz ffmpeg: {ffmpeg}")
    if not models.is_dir():
        raise FileNotFoundError(f"找不到 Topaz models: {models}")
    return ffmpeg, models


def setup_model_env(models_in_app: Path, user_models: Path | None) -> Path:
    """macOS 下 App 包内 models 可能不可写；可用用户目录 + 链到官方 models。"""
    target = user_models or (Path.home() / ".topaz_vt_models")
    target.mkdir(parents=True, exist_ok=True)
    # 若用户目录为空，链常见子目录名（不破坏已有自定义布局）
    for name in ("coreMLCache", "presets"):
        link = target / name
        src = models_in_app / name
        if src.is_dir() and not link.exists():
            try:
                link.symlink_to(src)
            except OSError:
                pass
    os.environ["TVAI_MODEL_DATA_DIR"] = str(target)
    os.environ["TVAI_MODEL_DIR"] = str(models_in_app)
    return target


def build_vf(tvai: str, post: str) -> str:
    parts = [p.strip() for p in (tvai, post) if p.strip()]
    if not parts:
        raise ValueError("TVAI_FILTER 未配置；请编辑 config/topaz_batch.env")
    return ",".join(parts)


def ffprobe_duration(path: Path) -> float | None:
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            return float(out.stdout.strip())
    except (ValueError, subprocess.TimeoutExpired):
        pass
    return None


def load_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_id_set(ids_file: Path) -> set[str]:
    ids: set[str] = set()
    for line in ids_file.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            ids.add(s.split()[0])
    return ids


def output_path(out_dir: Path, asset_id: str) -> Path:
    safe = re.sub(r"[^\w\-.]+", "_", asset_id)
    return out_dir / f"{safe}.mp4"


def read_state(state_path: Path) -> dict:
    if state_path.is_file():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {"completed": {}, "failed": {}}


def write_state(state_path: Path, state: dict) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_topaz_ffmpeg(
    ffmpeg: Path,
    input_path: Path,
    output_path: Path,
    vf: str,
    encoder_args: list[str],
    audio_mode: str,
) -> None:
    cmd = [
        str(ffmpeg),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-i", str(input_path),
        "-vf", vf,
        *encoder_args,
        "-map_metadata", "0",
        "-movflags", "use_metadata_tags+write_colr",
    ]
    if audio_mode == "copy":
        cmd.extend(["-map", "0:a?", "-c:a", "copy"])
    else:
        cmd.extend(["-an"])
    cmd.append(str(output_path))

    _log("执行: " + " ".join(shlex.quote(c) for c in cmd))
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg 退出码 {proc.returncode}")
    if not output_path.is_file() or output_path.stat().st_size < 1024:
        raise RuntimeError("输出文件过小或不存在")


def main() -> int:
    parser = argparse.ArgumentParser(description="本机 Topaz 批量超分 asset_library")
    parser.add_argument("--env-file", type=Path, default=None, help="topaz_batch.env 路径")
    parser.add_argument("--csv", type=Path, default=None, help="asset_library.csv")
    parser.add_argument("--asset-id", action="append", default=[], help="只处理指定 asset_id")
    parser.add_argument("--ids-file", type=Path, help="每行一个 asset_id")
    parser.add_argument("--max", type=int, default=0, help="最多处理条数（0=不限）")
    parser.add_argument("--max-width", type=int, default=None, help="仅处理宽度 <= N")
    parser.add_argument("--min-width", type=int, default=0, help="跳过宽度 < N")
    parser.add_argument("--force", action="store_true", help="覆盖已有输出")
    parser.add_argument("--dry-run", action="store_true", help="只列出将处理的文件")
    parser.add_argument("--list-pending", action="store_true", help="列出待处理并退出")
    args = parser.parse_args()

    env_path = args.env_file or Path(os.environ.get("TOPAZ_BATCH_ENV", DEFAULT_ENV))
    env_map = _parse_env_file(env_path)
    if not env_map and (ROOT / "config" / "topaz_batch.env.example").is_file():
        env_map = _parse_env_file(ROOT / "config" / "topaz_batch.env.example")
    if not env_path.is_file():
        _log(f"提示: 配置不存在 {env_path}，请从 topaz_batch.env.example 复制")

    app = find_topaz_app(_cfg("TOPAZ_APP", env_map) or None)
    if app is None and not args.dry_run and not args.list_pending:
        _log("错误: 未找到 Topaz（/Applications/Topaz Video AI.app 或 Topaz Video.app）")
        _log("  安装后设置 TOPAZ_APP 或编辑 config/topaz_batch.env")
        return 1

    ffmpeg_bin: Path | None = None
    if app is not None:
        ffmpeg_bin, models_dir = resolve_topaz_binaries(app)
        user_models = _cfg("TVAI_USER_MODELS", env_map) or None
        um = Path(user_models).expanduser() if user_models else None
        setup_model_env(models_dir, um)
        _log(f"Topaz: {app}")
        _log(f"ffmpeg: {ffmpeg_bin}")

    csv_path = args.csv or (settings.asset_library_dir / "asset_library.csv")
    if not csv_path.is_file():
        _log(f"错误: 找不到 CSV {csv_path}")
        return 1

    out_dir = Path(_cfg("OUTPUT_DIR", env_map) or (settings.processed_dir / "topaz"))
    state_path = out_dir / STATE_NAME
    if not args.dry_run and not args.list_pending:
        out_dir.mkdir(parents=True, exist_ok=True)

    tvai = _cfg("TVAI_FILTER", env_map)
    post = _cfg("POST_VF", env_map)
    try:
        vf = build_vf(tvai, post)
    except ValueError as e:
        if not args.dry_run and not args.list_pending:
            _log(f"错误: {e}")
            return 1
        vf = ""

    enc_raw = _cfg("ENCODER_ARGS", env_map) or "-c:v h264_videotoolbox -profile:v high -pix_fmt yuv420p -b:v 8M"
    encoder_args = shlex.split(enc_raw)
    audio_mode = (_cfg("AUDIO_MODE", env_map) or "none").lower()

    cfg_max_w = int(_cfg("MAX_SOURCE_WIDTH", env_map) or "0")
    max_width = args.max_width if args.max_width is not None else (cfg_max_w if cfg_max_w > 0 else None)

    id_filter: set[str] | None = None
    if args.asset_id:
        id_filter = set(args.asset_id)
    if args.ids_file:
        extra = load_id_set(args.ids_file)
        id_filter = extra if id_filter is None else id_filter & extra

    rows = load_csv_rows(csv_path)
    state = read_state(state_path)
    pending: list[tuple[str, Path, Path]] = []

    for row in rows:
        asset_id = (row.get("asset_id") or row.get("\ufeffasset_id") or "").strip()
        if not asset_id:
            continue
        if id_filter is not None and asset_id not in id_filter:
            continue

        local = (row.get("local_path") or "").strip()
        if not local:
            continue
        src = Path(local)
        if not src.is_file():
            continue

        try:
            w = int(float(row.get("width") or 0))
        except ValueError:
            w = 0
        if w and w < args.min_width:
            continue
        if max_width is not None and w > max_width:
            continue

        dst = output_path(out_dir, asset_id)
        if dst.is_file() and not args.force:
            if state.get("completed", {}).get(asset_id) == str(dst):
                continue
            if dst.stat().st_size > 1024 * 1024:
                continue

        pending.append((asset_id, src, dst))

    _log(f"待处理 {len(pending)} 条 → {out_dir}")
    if args.list_pending or args.dry_run:
        for aid, src, dst in pending[: (args.max or len(pending))]:
            print(f"{aid}\t{src}\t→\t{dst}")
        return 0

    if ffmpeg_bin is None:
        return 1

    limit = args.max if args.max > 0 else len(pending)
    done = 0
    for asset_id, src, dst in pending:
        if done >= limit:
            break
        _log(f"── [{done + 1}/{min(limit, len(pending))}] {asset_id} ({src.name})")
        dur = ffprobe_duration(src)
        if dur:
            _log(f"   源时长 {dur / 60:.1f} min")

        t0 = time.time()
        try:
            run_topaz_ffmpeg(ffmpeg_bin, src, dst, vf, encoder_args, audio_mode)
            elapsed = time.time() - t0
            state.setdefault("completed", {})[asset_id] = str(dst)
            state.setdefault("failed", {}).pop(asset_id, None)
            state["last_success"] = {
                "asset_id": asset_id,
                "output": str(dst),
                "seconds": round(elapsed, 1),
                "at": datetime.now(timezone.utc).isoformat(),
            }
            write_state(state_path, state)
            _log(f"   完成 {elapsed / 60:.1f} min → {dst}")
            done += 1
        except Exception as e:
            _log(f"   失败: {e}")
            state.setdefault("failed", {})[asset_id] = {
                "error": str(e),
                "at": datetime.now(timezone.utc).isoformat(),
            }
            write_state(state_path, state)

    _log(f"本轮完成 {done} 条；状态文件 {state_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
