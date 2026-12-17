#!/usr/bin/env python3
"""
Download songs already in Suno /create → My Workspace (no new generation).
Cards are newest-first: card 0 = latest generation.

Examples (sleep + spa, 50 tracks each, 2 per Suno submit):
  # Sleep generated AFTER spa (sleep on top):
  python3 suno_download_pending.py --category sleep --count 50
  python3 suno_download_pending.py --category spa --count 50 --skip 50

  # Spa generated AFTER sleep (spa on top) — typical after suno_batch_auto order:
  python3 suno_download_pending.py --category spa --count 50
  python3 suno_download_pending.py --category sleep --count 50 --skip 50

  Or: ./download_sleep_spa.sh sleep-first | spa-first
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import Page, sync_playwright

from suno_workspace import (
    click_download_format,
    click_more_options,
    hover_download_menu,
    infer_category_from_output_dir,
    prepare_workspace,
    resolve_category_dir,
    scroll_workspace_top,
    workspace_clip_count,
    workspace_clip_info,
)

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
INBOX_DIR = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
LIBRARY_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac"}


def log(msg: str, indent: int = 0) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def clear_locks() -> None:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)


def count_existing(cat_dir: Path) -> int:
    if not cat_dir.exists():
        return 0
    return sum(
        1
        for f in cat_dir.iterdir()
        if f.is_file() and f.suffix.lower() in AUDIO_EXTS and not f.name.startswith("._")
    )


def _close_menu(page: Page) -> None:
    try:
        page.keyboard.press("Escape")
        time.sleep(0.3)
    except Exception:
        pass


def _save_download(page: Page, trigger_fn) -> Path | None:
    try:
        with page.expect_download(timeout=40_000) as dl_info:
            trigger_fn()
        dl = dl_info.value
        name = dl.suggested_filename or "suno_download"
        dest = INBOX_DIR / name
        if dest.exists():
            dest = INBOX_DIR / f"{dest.stem}_{int(time.time())}{dest.suffix}"
        dl.save_as(str(dest))
        return dest
    except Exception as e:
        log(f"save_download error: {e}", indent=3)
        return None


def next_page(page: Page) -> bool:
    try:
        btn = page.locator("button[aria-label='Next page']").first
        btn.wait_for(state="visible", timeout=4000)
        if btn.is_disabled():
            return False
        btn.click()
        time.sleep(2)
        scroll_workspace_top(page)
        time.sleep(1)
        log("  📄  翻到下一页")
        return workspace_clip_count(page) > 0
    except Exception:
        return False


def download_card(page: Page, card_index: int) -> Path | None:
    """⋯ menu → Download → WAV/MP3 (JS click for menu; avoids viewport issues)."""
    _close_menu(page)
    try:
        if not click_more_options(page, card_index):
            log(f"    card {card_index}: 无法打开 ⋯ 菜单", indent=2)
            _close_menu(page)
            return None
        time.sleep(0.8)

        if not hover_download_menu(page):
            log(f"    card {card_index}: 找不到 Download 菜单", indent=2)
            _close_menu(page)
            return None

        def _trigger():
            if not click_download_format(page):
                raise RuntimeError("no WAV/MP3 format button")

        dl_path = _save_download(page, _trigger)
        if dl_path:
            _close_menu(page)
            return dl_path
    except Exception as e:
        log(f"    card {card_index} error: {e}", indent=2)
    _close_menu(page)
    return None


def main() -> None:
    global LIBRARY_ROOT

    parser = argparse.ArgumentParser()
    parser.add_argument("--category", default="rnb", help="Category folder name")
    parser.add_argument("--count", type=int, default=10, help="How many songs to download")
    parser.add_argument(
        "--skip",
        type=int,
        default=0,
        help="Skip newest N workspace cards (e.g. 50 = skip latest batch)",
    )
    parser.add_argument(
        "--library-root",
        type=Path,
        default=None,
        help="Output library root (default: stateverge_suno on SV_TRANSFER)",
    )
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Only open workspace and print clip count, then exit",
    )
    parser.add_argument(
        "--no-prompt",
        action="store_true",
        help="Close browser without waiting for Enter",
    )
    parser.add_argument(
        "--card-skips",
        type=str,
        default="",
        help="Comma-separated workspace card offsets (newest=0), e.g. 0,2,4,6,8,10",
    )
    parser.add_argument(
        "--plan",
        type=str,
        default="",
        help="Multi-album plan: category:count:skip,... (newest workspace card = 0)",
    )
    args = parser.parse_args()

    lib_override = args.library_root.expanduser().resolve() if args.library_root else None

    download_plans: list[tuple[str, int, int, Path]] = []
    if args.plan.strip():
        for chunk in args.plan.split(","):
            parts = chunk.strip().split(":")
            if len(parts) != 3:
                log(f"❌  plan 格式错误: {chunk}（需要 category:count:skip）")
                sys.exit(1)
            cat, count_s, skip_s = parts
            download_plans.append(
                (
                    cat,
                    int(count_s),
                    int(skip_s),
                    resolve_category_dir(lib_override, cat),
                )
            )
    else:
        inferred = infer_category_from_output_dir(lib_override)
        if inferred and args.category == "rnb":
            args.category = inferred
        download_plans.append(
            (args.category, args.count, args.skip, resolve_category_dir(lib_override, args.category))
        )

    for cat, count, skip, cat_dir in download_plans:
        cat_dir.mkdir(parents=True, exist_ok=True)
        log(f"计划: {cat}  下载 {count} 首  workspace_skip={skip}  →  {cat_dir}")
        log(f"  当前已有: {count_existing(cat_dir)} 首")

    clear_locks()

    saved, failed = 0, 0

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True,
            downloads_path=str(INBOX_DIR),
            viewport={"width": 1680, "height": 1000},
            args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
        )
        page = ctx.new_page()
        n_clips = prepare_workspace(page, wait_sec=50)
        info = workspace_clip_info(page)
        log(f"Workspace 歌曲卡: {n_clips} 张  (视图: {info.get('mode', '?')})")

        if args.probe:
            log(f"右侧 Workspace 面板宽度: {info.get('panel_width')}")
            if not args.no_prompt and sys.stdin.isatty():
                input("\n探测完成，按 Enter 关闭 … ")
            ctx.close()
            return

        if n_clips == 0:
            shot = Path(__file__).parent / "debug_download_probe.png"
            page.screenshot(path=str(shot))
            log(f"❌  未检测到歌曲卡，截图: {shot}")
            ctx.close()
            sys.exit(1)

        CARDS_PER_PAGE = 25
        cursor_offset = 0
        page_card = 0

        def _sync_cursor_to(target_offset: int) -> bool:
            """在同一浏览器会话内翻页定位，不重复刷新 /create。"""
            nonlocal cursor_offset, page_card
            while cursor_offset < target_offset:
                page_card += 1
                n_on_page = workspace_clip_count(page)
                if page_card < n_on_page:
                    cursor_offset += 1
                    continue
                if not next_page(page):
                    return False
                page_card = 0
                cursor_offset += 1
            return page_card < workspace_clip_count(page)

        log("前台模式：请在弹出的 Chromium 窗口保持 Suno /create 页面可见，勿最小化。")

        for plan_idx, (category, plan_count, plan_skip, cat_dir) in enumerate(download_plans, 1):
            already = count_existing(cat_dir)
            need = max(0, plan_count - already)
            if need <= 0:
                log(f"\n── 专辑 [{plan_idx}/{len(download_plans)}] {category} 已满 {already}/{plan_count}，跳过 ──")
                if not args.card_skips.strip():
                    resume_skip = plan_skip + plan_count
                    if resume_skip > cursor_offset:
                        if not _sync_cursor_to(resume_skip):
                            log(f"  ⚠️  无法定位到 offset {resume_skip}", indent=1)
                continue

            if args.plan.strip():
                log(f"\n── 专辑 [{plan_idx}/{len(download_plans)}] {category}（已有 {already}，再下 {need} 首）──")

            card_offsets: list[int]
            if args.card_skips.strip():
                card_offsets = [int(x.strip()) for x in args.card_skips.split(",") if x.strip()]
                log(f"按指定卡片下载: {card_offsets}")
            else:
                start_skip = plan_skip + already
                if not _sync_cursor_to(start_skip):
                    log(f"  ⚠️  无法定位到 workspace offset {start_skip}", indent=1)
                    failed += need
                    continue
                card_offsets = [start_skip + i for i in range(need)]

            retry = 0
            max_retry = 2

            for i, offset in enumerate(card_offsets):
                if args.card_skips.strip():
                    if not _sync_cursor_to(offset):
                        log(f"  ⚠️  card offset {offset} 不可用，跳过", indent=1)
                        failed += 1
                        continue
                elif i > 0:
                    page_card += 1
                    cursor_offset += 1
                    if page_card >= workspace_clip_count(page):
                        if not next_page(page):
                            log("  ⚠️  已到最后一页，停止。", indent=1)
                            break
                        page_card = 0

                log(
                    f"下载 {category} 第 {already + i + 1}/{plan_count} 首 "
                    f"(offset={cursor_offset}, page_card={page_card}) …"
                )
                inbox_path = download_card(page, page_card)

                if inbox_path and inbox_path.exists():
                    ext = inbox_path.suffix.lower()
                    seq = count_existing(cat_dir) + 1
                    dest = cat_dir / f"{category}_{seq:03d}{ext}"
                    shutil.move(str(inbox_path), str(dest))
                    log(f"  ✅  {dest.name}", indent=1)
                    saved += 1
                    retry = 0
                else:
                    retry += 1
                    failed += 1
                    if retry < max_retry:
                        log(f"  ⚠️  失败（{retry}/{max_retry}），重试 …", indent=1)
                        time.sleep(2)
                        i -= 1
                    else:
                        retry = 0

        log(f"\n完成！  成功: {saved}  失败: {failed}")
        if len(download_plans) == 1:
            log(f"已有总数: {count_existing(download_plans[0][3])} 首")
            log(f"目录: {download_plans[0][3]}")
        else:
            for category, _, _, cat_dir in download_plans:
                log(f"  {category}: {count_existing(cat_dir)} 首  →  {cat_dir}")
        if not args.no_prompt and sys.stdin.isatty():
            input("\n按 Enter 关闭浏览器 … ")
        ctx.close()


if __name__ == "__main__":
    main()
