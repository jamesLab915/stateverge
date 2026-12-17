#!/usr/bin/env python3
"""
Suno Auto Generate + Download
Usage:
  python suno_auto_gen_dl.py --prompts suno_prompts.json
  python suno_auto_gen_dl.py --category calm_piano --n 3
  python suno_auto_gen_dl.py --prompts my.json --out /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno
  python suno_auto_gen_dl.py --download-only          # 只拉取已生成歌曲
  python suno_auto_gen_dl.py --list-credits           # 查看账户余量

流程（API 模式，比浏览器快 5-10x）：
  1. 启动 Chromium 持久化 profile（登录一次长期有效）
  2. Bootstrap — 捕获 Suno Auth 头（访问 /me 触发 XHR）
  3. 调用 generate_v2 API 提交 prompt
  4. 轮询 /feed/ 等待 status=complete
  5. urllib.request 直接下载 audio_url → MP3
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright

from suno_api_client import DEFAULT_MODEL, SunoApiClient, StudioClip
from suno_workspace import dismiss_suno_modals
from suno_dedup import file_md5, scan_md5_index, save_ledger

# ── Defaults ──────────────────────────────────────────────────────────────────
PROFILE_DIR  = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
LIBRARY_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
INBOX_DIR    = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
PROMPTS_FILE = Path(__file__).parent / "suno_prompts.json"

POLL_INTERVAL = 5        # 秒，轮询间隔
GENERATE_TIMEOUT = 300   # 秒，单首生成超时
DOWNLOAD_TIMEOUT = 120   # 秒，单文件下载超时
MIN_FILE_BYTES   = 50_000  # < 50 KB 视为无效文件

# ── Logging ───────────────────────────────────────────────────────────────────
def log(msg: str, indent: int = 0) -> None:
    ts  = datetime.now().strftime("%H:%M:%S")
    pad = "  " * indent
    print(f"[{ts}] {pad}{msg}", flush=True)


# ── Browser ───────────────────────────────────────────────────────────────────
def launch_context(p, *, headless: bool = False):
    """Launch persistent Chromium context (reuses login session)."""
    for lock in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / lock).unlink(missing_ok=True)

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    log(f"启动 Chromium ({'headless' if headless else 'headful'}) …")
    return p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        accept_downloads=False,
        viewport={"width": 1280, "height": 800},
        args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
    )


def ensure_logged_in(page) -> None:
    page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=30_000)
    time.sleep(2)
    dismiss_suno_modals(page)
    for sel in ("text=Sign in", "text=Log in", "a[href*='sign-in']"):
        try:
            if page.locator(sel).first.is_visible(timeout=2000):
                log("⚠️  未登录，请在浏览器中完成登录后按 Enter …")
                input()
                return
        except Exception:
            pass
    log("✅  已登录")


# ── Download ──────────────────────────────────────────────────────────────────
def download_mp3(url: str, dest: Path) -> bool:
    """Stream download audio_url → dest. Returns True on success."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT) as r:
            data = r.read()
        if len(data) < MIN_FILE_BYTES:
            log(f"      文件太小 ({len(data)} bytes)，跳过", indent=3)
            return False
        tmp.write_bytes(data)
        tmp.rename(dest)
        return True
    except Exception as e:
        log(f"      下载异常: {e}", indent=3)
        tmp.unlink(missing_ok=True)
        return False


# ── Generate + Wait ───────────────────────────────────────────────────────────
def generate_and_wait(
    client: SunoApiClient,
    entry: dict,
    *,
    n: int = 2,
    timeout_sec: int = GENERATE_TIMEOUT,
    model: str | None = None,
) -> list[StudioClip]:
    """Submit prompt n times (Suno returns 2 clips per call), wait until complete."""
    style   = entry.get("style", "")
    prompt  = entry.get("prompt", "")
    title   = entry.get("title", "")
    no_vox  = bool(entry.get("no_vocals", True))
    lyrics  = (entry.get("lyrics") or "").strip()
    if no_vox:
        lyrics = ""

    full_prompt = f"{style}. {prompt}".strip(". ") if style else prompt
    is_custom = bool(lyrics) and not no_vox
    mv = (model or entry.get("model") or "").strip() or None

    # Suno generate_v2 returns 2 clips per call; submit ceil(n/2) times
    submits = max(1, -(-n // 2))
    all_ids: list[str] = []

    for s in range(submits):
        log(f"  → 提交 {s+1}/{submits} …", indent=2)
        try:
            kwargs: dict = {
                "prompt": lyrics if is_custom else full_prompt,
                "is_custom": is_custom,
                "tags": style if is_custom else "",
                "title": title,
                "make_instrumental": no_vox,
            }
            if mv:
                kwargs["model"] = mv
            clips = client.generate_v2(**kwargs)
            ids = [c.get("id", "") for c in clips if c.get("id")]
            all_ids.extend(ids)
            log(f"    clip ids: {ids}", indent=3)
            if s < submits - 1:
                time.sleep(6)
        except Exception as e:
            log(f"    ❌ 提交失败: {e}", indent=3)

    if not all_ids:
        log("  ❌ 无 clip id，跳过等待", indent=2)
        return []

    log(f"  ⏳ 等待 {len(all_ids)} 首生成（最长 {timeout_sec}s）…", indent=2)
    ready = client.wait_clips(all_ids, timeout_sec=timeout_sec, poll_sec=POLL_INTERVAL)

    done   = [c for c in ready if c.status in ("complete", "streaming") and c.audio_url]
    errors = [c for c in ready if c.status == "error"]
    if errors:
        log(f"  ⚠️  {len(errors)} 首生成失败（Suno 返回 error）", indent=2)
    if not done:
        log("  ❌ 无可用 clip", indent=2)
    return done[:n]


# ── Save clip ─────────────────────────────────────────────────────────────────
def save_clip(
    clip: StudioClip,
    *,
    category: str,
    seq: int,
    cat_dir: Path,
    known_hashes: set[str],
    md5_index: dict,
) -> Path | None:
    dest = cat_dir / f"{category}_{seq:03d}.mp3"
    log(f"  ↓ {dest.name}  ← {clip.title[:50] or clip.id}", indent=2)
    if not download_mp3(clip.audio_url, dest):
        return None
    try:
        digest = file_md5(dest)
    except OSError:
        digest = ""
    if digest and digest in known_hashes:
        prior = md5_index.get(digest)
        log(f"    ⏭️  全局重复 MD5，丢弃 (已有 {prior.name if prior else '?'})", indent=3)
        dest.unlink(missing_ok=True)
        return None
    if digest:
        known_hashes.add(digest)
        md5_index[digest] = dest
    log(f"  ✅ {dest.name}  ({dest.stat().st_size // 1024} KB)", indent=2)
    return dest


# ── Download-only mode ────────────────────────────────────────────────────────
def run_download_only(client: SunoApiClient, *, out_dir: Path, limit: int = 50) -> list[Path]:
    """拉取账户最新 clips，按 status=complete 下载到 out_dir。"""
    log(f"📥  下载模式：拉取最新 {limit} 首 …")
    clips_raw = client.fetch_recent_clips(limit=limit)
    log(f"    API 返回 {len(clips_raw)} 条")

    out_dir.mkdir(parents=True, exist_ok=True)
    md5_index  = scan_md5_index(out_dir)
    known_hashes = set(md5_index.keys())
    saved: list[Path] = []

    for raw in clips_raw:
        clip = StudioClip.from_dict(raw)
        if clip.status not in ("complete", "streaming") or not clip.audio_url:
            continue
        safe_title = "".join(c if c.isalnum() or c in " _-" else "_" for c in clip.title)[:60]
        dest = out_dir / f"{safe_title or clip.id}.mp3"
        if dest.exists():
            log(f"    已存在: {dest.name}", indent=1)
            continue
        log(f"  ↓ {dest.name}", indent=1)
        if download_mp3(clip.audio_url, dest):
            try:
                digest = file_md5(dest)
            except OSError:
                digest = ""
            if digest and digest in known_hashes:
                dest.unlink(missing_ok=True)
                continue
            if digest:
                known_hashes.add(digest)
                md5_index[digest] = dest
            saved.append(dest)

    log(f"✅  下载完成：{len(saved)} 首 → {out_dir}")
    return saved


# ── Credits check ─────────────────────────────────────────────────────────────
def show_billing_status(client: SunoApiClient) -> dict:
    """Return billing snapshot and log human-readable summary."""
    info: dict = {}
    try:
        info = client.get_billing() or {}
    except Exception as e:
        log(f"⚠️  无法读取账户信息: {e}")
        return info

    credits = info.get("total_credits_left", info.get("credits", "?"))
    active = bool(info.get("is_active"))
    sub_type = info.get("subscription_type")
    monthly_limit = info.get("monthly_limit")
    monthly_usage = info.get("monthly_usage")

    models = info.get("models") or []
    usable = [m.get("external_key") for m in models if m.get("can_use")]
    pro_locked = [
        m.get("external_key")
        for m in models
        if not m.get("can_use") and "pro" in (m.get("badges") or [])
    ]

    plan_label = "active" if active else "free/inactive"
    if sub_type:
        plan_label = str(sub_type)

    log(f"💳  积分: {credits}  |  计划: {plan_label}  |  月额度: {monthly_usage}/{monthly_limit}")
    if usable:
        log(f"    可用模型: {', '.join(usable)}", indent=0)
    if pro_locked:
        log(f"    PRO 模型(未解锁): {', '.join(pro_locked[:4])}{'…' if len(pro_locked) > 4 else ''}", indent=0)

    try:
        from suno_api_client import API_BASE

        session = client._get_json(f"{API_BASE}/session/")
        user = session.get("user") or {}
        uname = user.get("username") or user.get("email") or user.get("display_name")
        if uname:
            log(f"    账号: {uname}")
    except Exception:
        pass

    info["_usable_models"] = usable
    info["_pro_locked_models"] = pro_locked
    return info


def show_credits(client: SunoApiClient) -> None:
    show_billing_status(client)


def pick_suno_model(billing: dict | None = None) -> str:
    """Prefer premium v5 models when unlocked, else best available."""
    override = os.environ.get("SUNO_MODEL", "").strip()
    if override:
        return override
    billing = billing or {}
    usable = billing.get("_usable_models") or [
        m.get("external_key")
        for m in (billing.get("models") or [])
        if m.get("can_use") and m.get("external_key")
    ]
    for key in ("chirp-fenix", "chirp-crow", "chirp-bluejay", "chirp-auk", "chirp-v4", "chirp-auk-turbo"):
        if key in usable:
            return key
    return DEFAULT_MODEL


# ── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(description="Suno API 自动生成 + 下载")
    parser.add_argument("--prompts",   type=Path, default=None,
                        help="JSON prompts 文件（默认 suno_prompts.json）")
    parser.add_argument("--category",  default=None,
                        help="只跑指定 category（留空 = 全部）")
    parser.add_argument("--n",         type=int, default=None,
                        help="每个 category 下载几首（覆盖 prompts 中的 n_songs）")
    parser.add_argument("--out",       type=Path, default=None,
                        help="输出根目录（默认 LIBRARY_ROOT）")
    parser.add_argument("--headless",  action="store_true",
                        help="无头模式（已登录时推荐）")
    parser.add_argument("--download-only", action="store_true",
                        help="不生成，只拉取账户最新已完成歌曲")
    parser.add_argument("--dl-limit",  type=int, default=50,
                        help="--download-only 模式拉取数量（默认 50）")
    parser.add_argument("--list-credits", action="store_true",
                        help="仅显示账户 credits 余量后退出")
    parser.add_argument("--timeout",   type=int, default=GENERATE_TIMEOUT,
                        help=f"单首生成超时秒数（默认 {GENERATE_TIMEOUT}）")
    parser.add_argument(
        "--model",
        default=None,
        help=f"Suno mv model (default: auto from plan or {DEFAULT_MODEL})",
    )
    args = parser.parse_args()

    library_root = (args.out or LIBRARY_ROOT).expanduser().resolve()
    library_root.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        ctx  = launch_context(p, headless=args.headless)
        page = ctx.new_page()
        page.set_default_timeout(45_000)

        ensure_logged_in(page)

        log("🔑  Bootstrap API 会话 …")
        client = SunoApiClient(page, ctx.request)
        try:
            client.bootstrap()
            log("✅  API 会话就绪")
        except Exception as e:
            log(f"❌  Bootstrap 失败: {e}")
            ctx.close()
            sys.exit(1)

        if args.list_credits:
            show_credits(client)
            ctx.close()
            return

        if args.download_only:
            run_download_only(client, out_dir=library_root, limit=args.dl_limit)
            ctx.close()
            return

        billing = show_billing_status(client)
        model = (args.model or pick_suno_model(billing)).strip()
        log(f"🎛️  使用模型: {model}")

        # ── 加载 prompts ──────────────────────────────────────────────────────
        prompts_path = (args.prompts or PROMPTS_FILE).expanduser().resolve()
        if not prompts_path.exists():
            log(f"❌  找不到 prompts 文件: {prompts_path}")
            ctx.close()
            sys.exit(1)

        prompts: list[dict] = json.loads(prompts_path.read_text(encoding="utf-8"))
        prompts = [e for e in prompts if "category" in e]

        if args.category:
            prompts = [e for e in prompts if e["category"] == args.category]
            if not prompts:
                log(f"❌  未找到 category: {args.category}")
                ctx.close()
                sys.exit(1)

        log(f"📋  共 {len(prompts)} 个 category  (model={model})")

        stats = {"submitted": 0, "downloaded": 0, "skipped": 0, "failed": 0}
        md5_index    = scan_md5_index(library_root)
        known_hashes = set(md5_index.keys())

        for idx, entry in enumerate(prompts, 1):
            cat   = entry["category"]
            n_req = args.n if args.n is not None else int(entry.get("n_songs", 2))
            wait  = int(entry.get("wait_sec", args.timeout))

            log(f"\n{'─'*54}")
            log(f"  [{idx}/{len(prompts)}]  {cat}  →  {n_req} 首")
            log(f"{'─'*54}")

            # Check target
            target = int(entry.get("target", 0))
            if target > 0:
                cat_dir = library_root / cat
                existing = sum(
                    1 for f in cat_dir.glob("*.mp3")
                    if not f.name.startswith("._")
                ) if cat_dir.exists() else 0
                if existing >= target:
                    log(f"✅  已达标 {existing}/{target}，跳过", indent=1)
                    stats["skipped"] += 1
                    continue
                n_req = min(n_req, target - existing)
                log(f"    目标 {target}，当前 {existing}，本次生成 {n_req}", indent=1)
            else:
                cat_dir = library_root / cat

            cat_dir.mkdir(parents=True, exist_ok=True)
            existing_count = sum(
                1 for f in cat_dir.glob("*.mp3") if not f.name.startswith("._")
            )

            # Generate
            try:
                clips = generate_and_wait(client, entry, n=n_req, timeout_sec=wait, model=model)
                stats["submitted"] += 1
            except Exception as e:
                log(f"❌  生成失败: {e}", indent=1)
                stats["failed"] += 1
                continue

            # Save
            saved: list[Path] = []
            for clip in clips:
                seq  = existing_count + len(saved) + 1
                path = save_clip(
                    clip,
                    category=cat,
                    seq=seq,
                    cat_dir=cat_dir,
                    known_hashes=known_hashes,
                    md5_index=md5_index,
                )
                if path:
                    saved.append(path)

            stats["downloaded"] += len(saved)
            if len(saved) < n_req:
                log(f"  ⚠️  仅保存 {len(saved)}/{n_req} 首", indent=1)

            try:
                save_ledger(library_root)
            except Exception:
                pass

            # Cooldown between categories
            if idx < len(prompts):
                cooldown = int(entry.get("submit_gap", 15))
                log(f"  💤  冷却 {cooldown}s …", indent=1)
                time.sleep(cooldown)

        # ── Summary ───────────────────────────────────────────────────────────
        log(f"\n{'═'*54}")
        log("✅  全部完成！")
        log(f"   提交: {stats['submitted']}  下载: {stats['downloaded']}  "
            f"跳过: {stats['skipped']}  失败: {stats['failed']}")
        log(f"   输出: {library_root}")
        log(f"{'═'*54}")

        show_credits(client)
        ctx.close()


if __name__ == "__main__":
    main()
