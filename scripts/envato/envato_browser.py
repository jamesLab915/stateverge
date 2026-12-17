#!/usr/bin/env python3
"""Playwright: one session, visit manifest URLs, download audio."""
from __future__ import annotations

import shutil
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright

from envato_core import (
    AUDIO_EXTS,
    INBOX_DIR,
    LICENSES_DIR,
    PROFILE_DIR,
    append_tracker,
    extract_item_id,
    item_already_acquired,
    log,
    next_seq_filename,
    _safe_filename,
)

ENVATO_BASE = "https://app.envato.com"


def _clear_profile_locks() -> None:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)


def _pause_if_tty(prompt: str) -> None:
    if sys.stdin.isatty():
        input(prompt)


def _selector_list(selectors: dict, key: str, defaults: list[str]) -> list[str]:
    raw = selectors.get(key, defaults)
    if isinstance(raw, str):
        return [raw]
    return list(raw or defaults)


def launch_context(p):
    _clear_profile_locks()
    log("打开浏览器（单次会话）…")
    return p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        headless=False,
        accept_downloads=True,
        downloads_path=str(INBOX_DIR),
        viewport={"width": 1440, "height": 900},
        args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
    )


def ensure_logged_in(page: Page) -> None:
    log("检查 Envato 登录 …")
    page.goto(ENVATO_BASE, wait_until="domcontentloaded", timeout=30_000)
    time.sleep(2)
    for sel in ["a[href*='sign-in']", "button:has-text('Sign in')", "text=Sign in"]:
        try:
            if page.locator(sel).first.is_visible(timeout=1500):
                log("⚠️  请在浏览器窗口登录 Envato Elements")
                _pause_if_tty("登录后按 Enter 继续… ")
                return
        except Exception:
            pass
    log("✅  已登录")


def handle_license_modal(page: Page, project_name: str, selectors: dict) -> bool:
    modal_cfg = selectors.get("license_modal", {})
    dialog_sel = modal_cfg.get("dialog", "[role='dialog'], [class*='Modal'], [class*='modal']")
    try:
        page.wait_for_selector(dialog_sel, timeout=4000)
        time.sleep(0.8)
    except Exception:
        return False

    log(f"    选择项目: {project_name}", indent=2)
    for sel in modal_cfg.get("project_input", ["input[placeholder*='project' i]"]):
        try:
            inp = page.locator(sel).first
            if inp.is_visible(timeout=1500):
                inp.fill(project_name)
                time.sleep(0.5)
                try:
                    page.locator(f"text={project_name}").first.click(timeout=2000)
                except Exception:
                    pass
                break
        except Exception:
            pass

    for sel in modal_cfg.get("confirm_button", [
        "button:has-text('Download')",
        "button:has-text('License & Download')",
        "button:has-text('Continue')",
        "[data-testid='download-confirm']",
    ]):
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=2000):
                btn.click()
                time.sleep(1.2)
                return True
        except Exception:
            pass
    return False


def _save_download(page: Page, trigger_fn) -> Path | None:
    try:
        with page.expect_download(timeout=60_000) as dl_info:
            trigger_fn()
        dl = dl_info.value
        dest = INBOX_DIR / (dl.suggested_filename or f"envato_{int(time.time())}")
        if dest.exists():
            dest = INBOX_DIR / f"{dest.stem}_{int(time.time())}{dest.suffix}"
        dl.save_as(str(dest))
        return dest
    except Exception as e:
        log(f"    下载超时/失败: {e}", indent=2)
        return None


def _extract_audio_from_zip(zip_path: Path) -> Path | None:
    extract_dir = zip_path.parent / f"_unzip_{zip_path.stem}_{int(time.time())}"
    extract_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)
        candidates = [
            p for p in extract_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in AUDIO_EXTS and not p.name.startswith("._")
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
        best = candidates[0]
        out = zip_path.with_suffix(best.suffix)
        shutil.move(str(best), str(out))
        return out
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)
        zip_path.unlink(missing_ok=True)


def download_manifest_item(
    page: Page,
    item: dict[str, Any],
    project_name: str,
    selectors: dict,
) -> str:
    """
    Returns: 'saved' | 'skipped' | 'failed'
    """
    url = item["url"]
    category = item["category"]
    root = item["root"]
    item_id = item.get("item_id") or extract_item_id(url)
    fallback_title = item.get("title") or item_id

    if item_already_acquired(item_id, url):
        log(f"⏭️  已在库 {fallback_title} ({item_id})", indent=1)
        return "skipped"

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        time.sleep(2)

        title = fallback_title
        try:
            title = page.locator("h1").first.inner_text(timeout=3000).strip() or title
        except Exception:
            pass
        safe_title = _safe_filename(title)

        dl_selectors = _selector_list(selectors, "download_button", [
            "[data-testid='button-download']",
            "button[data-testid='download-button']",
            "button:has-text('Download')",
        ])

        dl_path = None
        for sel in dl_selectors:
            try:
                btn = page.locator(sel).first
                if not btn.is_visible(timeout=2000):
                    continue
                dl_path = _save_download(page, lambda s=sel: page.locator(s).first.click())
                if dl_path:
                    break
            except Exception:
                pass

        if not dl_path and handle_license_modal(page, project_name, selectors):
            time.sleep(1)
            for sel in dl_selectors:
                dl_path = _save_download(page, lambda s=sel: page.locator(s).first.click())
                if dl_path:
                    break

        if not dl_path:
            shot = Path(__file__).parent / f"fail_{item_id}.png"
            page.screenshot(path=str(shot))
            log(f"❌  无法下载 {safe_title} — 截图 {shot.name}", indent=1)
            return "failed"

        if dl_path.suffix.lower() == ".zip":
            extracted = _extract_audio_from_zip(dl_path)
            if not extracted:
                log(f"❌  zip 无音频: {dl_path.name}", indent=1)
                return "failed"
            dl_path = extracted
        elif dl_path.suffix.lower() not in AUDIO_EXTS:
            dl_path.unlink(missing_ok=True)
            log(f"❌  非音频: {dl_path.name}", indent=1)
            return "failed"

        ext = dl_path.suffix.lower()
        dest = next_seq_filename(category, root, safe_title, ext)
        shutil.move(str(dl_path), str(dest))

        from datetime import datetime

        append_tracker({
            "download_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "category": category,
            "root": root,
            "item_id": item_id,
            "item_title": title,
            "item_url": url,
            "local_filename": dest.name,
            "local_path": str(dest),
            "license_file": "",
            "project_name": project_name,
            "used_in_video": "",
            "content_id_status": "pending",
            "notes": f"envato_dl;source={item.get('source', '')}",
        })
        log(f"✅  {dest.name}", indent=1)
        return "saved"

    except Exception as e:
        log(f"❌  {fallback_title}: {e}", indent=1)
        return "failed"


def run_download_queue(
    items: list[dict[str, Any]],
    project_name: str | dict[str, str],
    *,
    limit: int | None = None,
) -> dict[str, int]:
    """project_name: a single project for all items, or a {category: project} map
    so each item is licensed to the Envato project matching its destination
    channel rather than lumping every category into one project."""
    from envato_core import load_selectors

    selectors = load_selectors()
    stats = {"saved": 0, "skipped": 0, "failed": 0}

    if not items:
        log("队列已空，无需下载")
        return stats

    log(f"待下载 {len(items)} 首" + (f"（最多 {limit}）" if limit else ""))

    with sync_playwright() as p:
        ctx = launch_context(p)
        page = ctx.new_page()
        ensure_logged_in(page)

        for i, item in enumerate(items, 1):
            if limit is not None and stats["saved"] >= limit:
                break
            item_project = (
                project_name.get(item["category"], next(iter(project_name.values())))
                if isinstance(project_name, dict)
                else project_name
            )
            log(f"[{i}/{len(items)}] {item.get('title', '')[:50]} … (project: {item_project})")
            result = download_manifest_item(page, item, item_project, selectors)
            stats[result] += 1
            time.sleep(2)

        if sys.stdin.isatty():
            _pause_if_tty("\n按 Enter 关闭浏览器… ")
        ctx.close()

    return stats
