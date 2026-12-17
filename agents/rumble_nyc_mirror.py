"""Mirror the StateVerge NYC YouTube channel's PUBLIC videos to Rumble.

Rumble has no upload API and YouTube->Rumble auto-sync is blocked, so this mirrors
by re-uploading the actual files to the Rumble "StateVerge NYC" channel:

  1. Enumerate the channel's public /videos and /shorts via yt-dlp (only public
     content is listed on those tabs).
  2. For each video, use the local source file when available (mapped from
     data/youtube/upload_history.csv by video_id), otherwise download it with yt-dlp.
  3. Fetch title/description/tags from YouTube (yt-dlp) and upload to Rumble as public,
     reusing the verified browser upload flow in agents.rumble_uploader.
  4. Dedupe via a registry so the batch is resumable.

Usage:
    python3 -m agents.rumble_nyc_mirror --dry-run                 # build manifest, no upload
    python3 -m agents.rumble_nyc_mirror --kind long --limit 1     # mirror one long video
    python3 -m agents.rumble_nyc_mirror                           # mirror everything outstanding

Requires the Rumble agent profile to be logged in first:
    python3 -m agents.rumble_uploader --login   (or --login-creds with env vars)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT, load_config
from agents.rumble_uploader import (
    _browser_context,
    _is_logged_in,
    _upload_via_browser,
)

NYC_YOUTUBE_CHANNEL_ID = "UCqtKsGF2JGWQPYp0dgqB_hw"
NYC_RUMBLE_CHANNEL = "StateVerge NYC"
DEFAULT_NYC_CATEGORY = "Travel"

UPLOAD_HISTORY = CODE_ROOT / "data" / "youtube" / "upload_history.csv"
DEFAULT_REGISTRY = CODE_ROOT / "data" / "rumble" / "nyc_mirror_registry.json"
DEFAULT_DOWNLOADS = CODE_ROOT / "data" / "rumble" / "nyc_downloads"

TITLE_MAX = 100
DESCRIPTION_MAX = 2000

# Rumble standard accounts cap a single upload at 15 GB. Keep a safety margin: any
# local source above this is too big to push, so we fetch a 1080p-capped copy from
# YouTube instead (already H.264 MP4 and well under the limit).
RUMBLE_MAX_BYTES = 14 * 1024 * 1024 * 1024


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _yt_dlp() -> str:
    from shutil import which

    return which("yt-dlp") or "yt-dlp"


def _cookie_args(cfg: dict[str, Any] | None = None) -> list[str]:
    """yt-dlp browser-cookie args to get past YouTube's bot check on bulk pulls."""
    browser = "chrome"
    if cfg:
        browser = str(cfg.get("rumble_nyc_ytdlp_cookies_browser") or "chrome").strip()
    return ["--cookies-from-browser", browser] if browser else []


# --------------------------------------------------------------------------- #
# Enumeration + manifest
# --------------------------------------------------------------------------- #
def _channel_tab_url(kind: str) -> str:
    tab = "shorts" if kind == "short" else "videos"
    return f"https://www.youtube.com/channel/{NYC_YOUTUBE_CHANNEL_ID}/{tab}"


def _enumerate_public(kind: str, cfg: dict[str, Any] | None = None) -> list[dict[str, str]]:
    """List public videos on a channel tab via yt-dlp (flat, fast)."""
    cmd = [
        _yt_dlp(), "--flat-playlist", "--skip-download", "--no-warnings",
        *_cookie_args(cfg),
        "--print", "%(id)s\t%(title)s", _channel_tab_url(kind),
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False).stdout
    except (subprocess.TimeoutExpired, OSError):
        return []
    items: list[dict[str, str]] = []
    for line in out.splitlines():
        line = line.strip()
        if "\t" not in line:
            continue
        vid, title = line.split("\t", 1)
        vid = vid.strip()
        if len(vid) != 11:
            continue
        items.append({"video_id": vid, "title": title.strip(), "kind": kind})
    return items


def _history_local_map() -> dict[str, str]:
    """Map video_id -> last successful local upload source path."""
    out: dict[str, str] = {}
    if not UPLOAD_HISTORY.is_file():
        return out
    try:
        with UPLOAD_HISTORY.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if (row.get("status") or "") == "success" and row.get("video_id"):
                    vp = (row.get("video_path") or "").strip()
                    if vp:
                        out[row["video_id"]] = vp
    except OSError:
        pass
    return out


def build_manifest(kinds: tuple[str, ...], cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    hist = _history_local_map()
    manifest: list[dict[str, Any]] = []
    for kind in kinds:
        for item in _enumerate_public(kind, cfg):
            local = hist.get(item["video_id"])
            item["local_path"] = local if (local and os.path.isfile(local)) else None
            manifest.append(item)
    return manifest


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
def _registry_path(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg.get("rumble_nyc_registry") or DEFAULT_REGISTRY)).expanduser()


def load_registry(cfg: dict[str, Any]) -> dict[str, Any]:
    path = _registry_path(cfg)
    if not path.is_file():
        return {"uploads": [], "updated_at": _utc()}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data.get("uploads"), list):
            data["uploads"] = []
        return data
    except (json.JSONDecodeError, OSError):
        return {"uploads": [], "updated_at": _utc()}


def save_registry(data: dict[str, Any], cfg: dict[str, Any]) -> Path:
    path = _registry_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _done_ids(cfg: dict[str, Any]) -> set[str]:
    reg = load_registry(cfg)
    return {
        e.get("video_id")
        for e in reg.get("uploads") or []
        if e.get("video_id") and e.get("upload_status") == "uploaded"
    }


# --------------------------------------------------------------------------- #
# Per-video YouTube metadata + file acquisition
# --------------------------------------------------------------------------- #
def _fetch_info(video_id: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fetch title/description/tags for one video via yt-dlp (no download)."""
    cmd = [_yt_dlp(), "--skip-download", "--no-warnings", *_cookie_args(cfg),
           "--dump-single-json", f"https://www.youtube.com/watch?v={video_id}"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False).stdout
        data = json.loads(out)
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    tags = data.get("tags") if isinstance(data.get("tags"), list) else []
    return {
        "title": str(data.get("title") or ""),
        "description": str(data.get("description") or ""),
        "tags": [str(t) for t in tags][:10],
    }


def _download_video(video_id: str, cfg: dict[str, Any]) -> Path | None:
    """Download a public video to the downloads cache as mp4."""
    dl_dir = Path(str(cfg.get("rumble_nyc_downloads_dir") or DEFAULT_DOWNLOADS)).expanduser()
    dl_dir.mkdir(parents=True, exist_ok=True)
    out_tmpl = str(dl_dir / f"{video_id}.%(ext)s")
    # Cap at 1080p H.264 MP4 so even hour-long drives stay comfortably under Rumble's
    # 15 GB single-upload limit.
    cmd = [
        _yt_dlp(), "--no-warnings", "--no-playlist", *_cookie_args(cfg),
        "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/b[height<=1080]/b",
        "--merge-output-format", "mp4",
        "-o", out_tmpl,
        f"https://www.youtube.com/watch?v={video_id}",
    ]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=3600, check=False)
    except (subprocess.TimeoutExpired, OSError):
        return None
    cand = dl_dir / f"{video_id}.mp4"
    if cand.is_file():
        return cand
    for p in dl_dir.glob(f"{video_id}.*"):
        if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov"):
            return p
    return None


def _ensure_video_file(item: dict[str, Any], cfg: dict[str, Any]) -> tuple[Path | None, bool]:
    """Return (path, downloaded?) — local source if present and within Rumble's size
    limit, otherwise a 1080p-capped yt-dlp download.

    The NYC driving originals can be 20-30 GB (real-time hour-long clips) which exceed
    Rumble's 15 GB cap, so anything too large is mirrored from a compressed YouTube copy.
    """
    local = item.get("local_path")
    if local and os.path.isfile(local):
        try:
            too_big = os.path.getsize(local) > RUMBLE_MAX_BYTES
        except OSError:
            too_big = False
        if not too_big:
            return Path(local), False
    dl = _download_video(item["video_id"], cfg)
    return dl, dl is not None


# --------------------------------------------------------------------------- #
# Mirror orchestration
# --------------------------------------------------------------------------- #
def _effective_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    """Override Rumble upload settings for the NYC channel (public, NYC channel)."""
    eff = dict(cfg)
    eff["rumble_channel"] = str(cfg.get("rumble_nyc_channel") or NYC_RUMBLE_CHANNEL)
    eff["rumble_visibility"] = str(cfg.get("rumble_nyc_visibility") or "public")
    eff["rumble_primary_category"] = str(cfg.get("rumble_nyc_category") or DEFAULT_NYC_CATEGORY)
    return eff


def mirror(
    *,
    cfg: dict[str, Any],
    kinds: tuple[str, ...] = ("long", "short"),
    limit: int | None = None,
    dry_run: bool = False,
    headless: bool = True,
    keep_downloads: bool = False,
) -> dict[str, Any]:
    eff = _effective_cfg(cfg)
    manifest = build_manifest(kinds, eff)
    done = _done_ids(cfg)
    outstanding = [m for m in manifest if m["video_id"] not in done]
    targets = outstanding[: limit if limit is not None else len(outstanding)]

    summary = {
        "channel_id": NYC_YOUTUBE_CHANNEL_ID,
        "kinds": list(kinds),
        "public_total": len(manifest),
        "already_mirrored": len(manifest) - len(outstanding),
        "outstanding": len(outstanding),
        "local_present": sum(1 for m in manifest if m.get("local_path")),
        "need_download": sum(1 for m in manifest if not m.get("local_path")),
        "attempted": len(targets),
        "dry_run": dry_run,
    }

    if dry_run:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        summary["targets"] = [
            {"video_id": t["video_id"], "kind": t["kind"], "title": t["title"][:60],
             "source": "local" if t.get("local_path") else "download"}
            for t in targets
        ]
        return summary

    if not targets:
        print("Nothing outstanding to mirror.")
        return summary

    results: list[dict[str, Any]] = []
    uploaded = 0
    with _browser_context(eff, headless=headless) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not _is_logged_in(page, eff):
            return {**summary, "status": "error", "error": "not_logged_in",
                    "hint": "python3 -m agents.rumble_uploader --login"}

        for t in targets:
            vid = t["video_id"]
            try:
                res = _mirror_one(ctx, item=t, cfg=eff, keep_downloads=keep_downloads)
            except Exception as exc:  # one bad video must not kill the batch
                res = {"video_id": vid, "status": "failed", "stage": "exception",
                       "error": str(exc)}
            results.append(res)
            if res.get("status") == "uploaded":
                uploaded += 1
                _record(cfg, vid, t, res)
            detail = ""
            if res.get("status") != "uploaded":
                detail = f" :: stage={res.get('stage')} error={res.get('error')}"
            print(f"[{res.get('status')}] {vid} {t['title'][:50]}{detail}")

    summary["uploaded"] = uploaded
    summary["failed"] = sum(1 for r in results if r.get("status") == "failed")
    summary["results"] = results
    print(f"NYC mirror: {uploaded}/{len(targets)} uploaded")
    return summary


def _mirror_one(
    ctx: Any,
    *,
    item: dict[str, Any],
    cfg: dict[str, Any],
    keep_downloads: bool,
) -> dict[str, Any]:
    vid = item["video_id"]
    info = _fetch_info(vid, cfg)
    title = (info.get("title") or item.get("title") or vid)[:TITLE_MAX]
    description = (info.get("description") or "")[:DESCRIPTION_MAX]
    tags = info.get("tags") or []

    path, downloaded = _ensure_video_file(item, cfg)
    if path is None or not path.is_file():
        return {"video_id": vid, "status": "failed", "stage": "acquire",
                "error": "no local file and download failed"}

    try:
        res = _upload_via_browser(
            ctx, cfg=cfg, slug=vid, video_path=path, thumbnail=None,
            title=title, description=description, tags=tags,
        )
    except Exception as exc:
        res = {"ok": False, "stage": "browser", "error": str(exc)}

    if downloaded and not keep_downloads:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    if not res.get("ok"):
        return {"video_id": vid, "status": "failed", **res}
    return {"video_id": vid, "status": "uploaded", "title": title,
            "source": "download" if downloaded else "local",
            "final_url": res.get("final_url")}


def _record(cfg: dict[str, Any], vid: str, item: dict[str, Any], res: dict[str, Any]) -> None:
    reg = load_registry(cfg)
    entry = {
        "video_id": vid,
        "kind": item.get("kind"),
        "title": res.get("title"),
        "youtube_url": f"https://www.youtube.com/watch?v={vid}",
        "rumble_url": res.get("final_url"),
        "source": res.get("source"),
        "uploaded_at": _utc(),
        "upload_status": "uploaded",
    }
    uploads = [u for u in reg.get("uploads") or [] if u.get("video_id") != vid]
    uploads.append(entry)
    reg["uploads"] = uploads
    save_registry(reg, cfg)


def main() -> int:
    ap = argparse.ArgumentParser(description="Mirror StateVerge NYC public YouTube videos to Rumble.")
    ap.add_argument("--kind", choices=("long", "short", "all"), default="all")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--keep-downloads", action="store_true",
                    help="Keep yt-dlp downloads instead of deleting after upload.")
    ap.add_argument("--config", type=Path, default=None)
    args = ap.parse_args()

    cfg = load_config(args.config)
    kinds = ("long", "short") if args.kind == "all" else (args.kind,)
    summary = mirror(
        cfg=cfg,
        kinds=kinds,
        limit=args.limit,
        dry_run=args.dry_run,
        headless=not args.headed,
        keep_downloads=args.keep_downloads,
    )
    return 0 if summary.get("failed", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
