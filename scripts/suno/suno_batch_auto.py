#!/usr/bin/env python3
"""
Suno Batch Automation
- Persistent browser profile: login once manually, all future runs auto-login
- Submits prompts from suno_prompts.json
- Waits for generation, downloads each song
- Auto-classifies into category subfolders
- Prints a final summary
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import BrowserContext, Page, sync_playwright

from suno_dedup import file_md5, save_ledger, scan_md5_index

from suno_workspace import (
    click_download_format,
    click_more_options,
    dismiss_suno_modals,
    find_card_index_for_title,
    hover_download_menu,
    prepare_workspace,
    resolve_category_dir,
    scroll_workspace_top,
    workspace_clip_count,
    workspace_generating_at_top,
    workspace_top_clip_ids,
    workspace_top_titles,
)

# ── Paths ─────────────────────────────────────────────────────────────────────
PROFILE_DIR  = Path(os.environ.get("SUNO_PROFILE_DIR") or (Path.home() / "StateVerge" / "data" / "suno_browser_profile"))
INBOX_DIR    = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
LIBRARY_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
PROMPTS_FILE = Path(__file__).parent / "suno_prompts.json"

SUNO_CREATE  = "https://suno.com/create"
SUNO_LIBRARY = "https://suno.com/library"

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}

# How long (s) to wait between successive single-run prompts
BETWEEN_PROMPTS_COOLDOWN = 30

# ── Logging ───────────────────────────────────────────────────────────────────
def log(msg: str, indent: int = 0):
    ts  = datetime.now().strftime("%H:%M:%S")
    pad = "  " * indent
    print(f"[{ts}] {pad}{msg}", flush=True)


def sync_holiday_playlist(session: "SunoSession", category: str) -> None:
    """Keep one Suno Library playlist per holiday variant (manifest titles)."""
    try:
        from holiday_playlist_sync import load_holiday_profiles, sync_categories

        if not load_holiday_profiles(only_categories=[category]):
            return
        log(f"📋  同步 Suno 播放列表 [{category}] …")
        sync_categories(
            [category],
            page=session.page,
            request=session.ctx.request,
        )
    except Exception as exc:
        log(f"⚠️  播放列表同步跳过: {exc}", indent=1)

# ── Directory helpers ─────────────────────────────────────────────────────────
def ensure_dirs():
    for d in (PROFILE_DIR, INBOX_DIR, LIBRARY_ROOT):
        d.mkdir(parents=True, exist_ok=True)

def category_dir(category: str) -> Path:
    d = resolve_category_dir(LIBRARY_ROOT, category)
    d.mkdir(parents=True, exist_ok=True)
    return d

def _file_md5(path: Path) -> str:
    return file_md5(path)


def _category_hashes(category: str) -> set[str]:
    d = resolve_category_dir(LIBRARY_ROOT, category)
    if not d.exists():
        return set()
    return {_file_md5(f) for f in d.iterdir() if f.is_file() and f.suffix.lower() in AUDIO_EXTS and not f.name.startswith("._")}


def count_existing(category: str) -> int:
    """Count tracks in a category folder (numbered _NNN or slug _NN_title.mp3)."""
    d = resolve_category_dir(LIBRARY_ROOT, category)
    if not d.exists():
        return 0
    numbered = re.compile(
        rf"^{re.escape(category)}_(\d{{3}})\.({'|'.join(ext.lstrip('.') for ext in AUDIO_EXTS)})$",
        re.IGNORECASE,
    )
    slugged = re.compile(
        rf"^{re.escape(category)}_(\d{{2}})_.+\.({'|'.join(ext.lstrip('.') for ext in AUDIO_EXTS)})$",
        re.IGNORECASE,
    )
    indices: set[int] = set()
    for f in d.iterdir():
        if not f.is_file() or f.name.startswith("._"):
            continue
        m = numbered.match(f.name) or slugged.match(f.name)
        if m:
            indices.add(int(m.group(1)))
    return len(indices)

# ── Browser ───────────────────────────────────────────────────────────────────
def _clear_profile_locks():
    """Remove Chrome singleton lock files left by a previous session."""
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        path = PROFILE_DIR / name
        if path.exists() or path.is_symlink():
            path.unlink(missing_ok=True)
            log(f"  已清除锁文件: {name}")

def _env_flag(name: str, *, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def _kill_stale_profile_browsers() -> None:
    """Kill orphaned Chromium / Playwright processes for the Suno profile."""
    if _env_flag("SUNO_KEEP_BROWSER"):
        _clear_profile_locks()
        return
    import subprocess

    repo = Path(__file__).resolve().parents[1].parent
    script = repo / "scripts/seasonal/kill_suno_stale.sh"
    if script.is_file():
        try:
            env = {**os.environ, "SUNO_KILL_BATCH": "0"}
            subprocess.run(["bash", str(script)], check=False, capture_output=True, timeout=15, env=env)
            return
        except Exception:
            pass
    for pattern in (
        "suno_browser_profile",
        "Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chrome-headless-shell",
    ):
        try:
            subprocess.run(["pkill", "-f", pattern], check=False, capture_output=True)
        except Exception:
            pass
    time.sleep(2)


def launch_browser(p, *, relaunch: bool = False):
    if relaunch:
        _kill_stale_profile_browsers()
    else:
        _clear_profile_locks()
    ui_only = _env_flag("SUNO_UI_ONLY", default=True)
    headless = _env_flag("SUNO_HEADLESS", default=False)
    if ui_only and headless:
        log("  UI 模式（headless）— 提交与下载均走浏览器页面")
    elif ui_only:
        log("  UI 模式（headful）— 提交与下载均走浏览器页面")
    # Optional: use the system-installed Google Chrome instead of the bundled
    # chromium-for-testing build (set SUNO_CHANNEL=chrome|msedge|chrome-beta…).
    channel = os.environ.get("SUNO_CHANNEL", "").strip() or None
    log(f"启动 Chromium (持久化 profile{', headless' if headless else ''}"
        f"{', channel=' + channel if channel else ''}) …")
    kwargs = dict(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        accept_downloads=True,
        downloads_path=str(INBOX_DIR),
        viewport={"width": 1440, "height": 900},
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
        ],
    )
    if channel:
        kwargs["channel"] = channel
    return p.chromium.launch_persistent_context(**kwargs)


class SunoSession:
    """Persistent Playwright session with browser relaunch on crash/close."""

    def __init__(self, playwright):
        self.p = playwright
        self.ctx = launch_browser(playwright)
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(45_000)
        self.page.set_default_navigation_timeout(60_000)
        ensure_logged_in(self.page)

    def ensure_page(self) -> Page:
        try:
            if not self.page.is_closed():
                self.page.evaluate("() => true")
                return self.page
        except Exception:
            pass
        log("⚠️  浏览器已关闭，正在重新启动 …")
        try:
            self.ctx.close()
        except Exception:
            pass
        self.ctx = launch_browser(self.p, relaunch=True)
        self.page = self.ctx.new_page()
        ensure_logged_in(self.page)
        return self.page

    def close(self):
        try:
            self.ctx.close()
        except Exception:
            pass

def _is_logged_in(page: Page) -> bool:
    try:
        page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=30_000)
        time.sleep(3)
        # Suno shows "Sign in" link in the nav when logged out
        for sel in ("text=Sign in", "text=Log in", "text=Sign In", "a[href*='sign-in']"):
            try:
                if page.locator(sel).first.is_visible(timeout=2000):
                    return False
            except Exception:
                pass
        return True
    except Exception:
        return True  # assume logged in on navigation error

def ensure_logged_in(page: Page):
    if _is_logged_in(page):
        log("✅  Session 已存在，无需重新登录。")
    else:
        log("⚠️  未检测到登录状态。")
        if not sys.stdin.isatty():
            log("❌  无交互终端且未登录 — 请先运行: .venv_suno/bin/python3 scripts/suno/suno_reauth.py")
            raise RuntimeError("Suno session expired; run suno_reauth.py to re-login")
        log("    请在弹出的浏览器中完成登录（Google / Apple / 邮箱均可）。")
        log("    登录后留在 Suno 任意页面。")
        try:
            input("    登录完成后，按 Enter 继续 … ")
        except EOFError:
            raise RuntimeError("Suno session expired; run suno_reauth.py to re-login")
        log("✅  继续。")

# ── Prompt submission ─────────────────────────────────────────────────────────
def _click_first_visible(page: Page, selectors: list[str], timeout_ms: int = 5000) -> bool:
    for sel in selectors:
        try:
            el = page.locator(sel).first
            el.wait_for(state="visible", timeout=timeout_ms)
            el.click()
            return True
        except Exception:
            pass
    return False

def _fill_first_visible(page: Page, selectors: list[str], text: str, timeout_ms: int = 5000) -> bool:
    for sel in selectors:
        try:
            el = page.locator(sel).first
            el.wait_for(state="visible", timeout=timeout_ms)
            el.click()
            el.fill(text)
            return True
        except Exception:
            pass
    return False

def _entry_for_submit(entry: dict, submit_index: int) -> dict:
    """Rotate prompt_variants so each submit gets a different musical brief."""
    variants = entry.get("prompt_variants") or []
    if not variants:
        return entry
    raw = variants[submit_index % len(variants)]
    out = dict(entry)
    if isinstance(raw, str):
        out["prompt"] = raw
    elif isinstance(raw, dict):
        for key in ("prompt", "style", "title", "lyrics", "no_vocals"):
            if key in raw:
                out[key] = raw[key]
    return out


def _lyrics_field_visible(page: Page) -> bool:
    """Suno v5.5 Advanced: style tags textarea + contenteditable lyrics."""
    try:
        if page.locator("textarea[placeholder*=',' i]").first.is_visible(timeout=1500):
            return True
        return page.locator("[contenteditable=true]").first.is_visible(timeout=1500)
    except Exception:
        return False


def _ensure_create_mode(page: Page, *, advanced: bool = False) -> bool:
    if not advanced:
        try:
            page.evaluate(
                """() => {
                const b = [...document.querySelectorAll('button')].find(
                    e => (e.textContent || '').trim() === 'Simple'
                );
                b?.click();
            }"""
            )
            time.sleep(0.8)
        except Exception:
            pass
        return True

    if _lyrics_field_visible(page):
        return True

    page.evaluate(
        """() => {
        const b = [...document.querySelectorAll('button')].find(
            e => (e.textContent || '').trim() === 'Advanced'
        );
        b?.click();
    }"""
    )
    time.sleep(1.2)
    if _lyrics_field_visible(page):
        log("  ✓ Advanced 模式", indent=2)
        return True
    return False


def _ensure_vocal_not_instrumental(page: Page) -> None:
    """Turn OFF instrumental-only — profile often leaves this enabled."""
    for sel in (
        "button[aria-label='Check this to generate an instrumental only song']",
    ):
        try:
            btn = page.locator(sel).first
            btn.wait_for(state="attached", timeout=3000)
            pressed = (btn.get_attribute("aria-pressed") or "").lower() == "true"
            cls = (btn.get_attribute("class") or "").lower()
            if pressed or "active" in cls:
                page.evaluate("(s) => document.querySelector(s)?.click()", sel)
                time.sleep(0.4)
                log("  ✓ 已关闭 Instrumental", indent=2)
        except Exception:
            pass


def _fill_advanced_style(page: Page, style: str) -> bool:
    return bool(
        page.evaluate(
            """(text) => {
            const ta = [...document.querySelectorAll('textarea')].find(
                t => t.offsetParent && (t.placeholder.match(/,/g) || []).length >= 3
            );
            if (!ta) return false;
            ta.focus();
            ta.click();
            const d = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value');
            d.set.call(ta, text);
            ta.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }));
            return (ta.value || '').length > 10;
        }""",
            style,
        )
    )


def _fill_advanced_description(page: Page, desc: str) -> bool:
    return bool(
        page.evaluate(
            """(text) => {
            const ta = [...document.querySelectorAll('textarea')].find(
                t => t.offsetParent
                  && /song/i.test(t.placeholder || '')
                  && (t.placeholder.match(/,/g) || []).length < 2
            );
            if (!ta) return false;
            ta.focus();
            ta.click();
            const d = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value');
            d.set.call(ta, text);
            ta.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }));
            return (ta.value || '').length > 10;
        }""",
            desc,
        )
    )


def _fill_advanced_lyrics(page: Page, lyrics: str) -> bool:
    page.evaluate(
        """() => {
        document.querySelector("button[aria-label='Add your own lyrics']")?.click();
    }"""
    )
    time.sleep(0.8)
    try:
        ed = page.locator("[contenteditable=true]").first
        ed.wait_for(state="visible", timeout=5000)
        ed.click()
        page.keyboard.press("Meta+a")
        page.keyboard.press("Backspace")
        page.keyboard.insert_text(lyrics)
        filled = page.evaluate(
            "() => (document.querySelector('[contenteditable=true]')?.textContent || '').length"
        )
        return filled >= min(20, len(lyrics) // 3)
    except Exception:
        return False


def _submit_custom_vocal(page: Page, entry: dict) -> None:
    """Advanced mode (Suno v5.5): style tags + song description + contenteditable lyrics."""
    lyrics = (entry.get("lyrics") or "").strip()
    if not lyrics:
        raise RuntimeError("Advanced 模式需要 lyrics 字段")

    if not _ensure_create_mode(page, advanced=True):
        shot = Path(__file__).parent / "debug_custom_mode.png"
        page.screenshot(path=str(shot))
        raise RuntimeError(f"无法进入 Advanced 模式。截图: {shot}")

    _ensure_vocal_not_instrumental(page)

    style_text = ", ".join(
        s
        for s in (
            entry.get("style") or "",
            "full vocal song with melody",
            "NOT instrumental",
            "NOT drums-only",
        )
        if s
    )
    desc_text = entry.get("prompt") or entry.get("style") or ""
    if entry.get("title"):
        desc_text = f"{entry['title']}. {desc_text}"

    if not _fill_advanced_style(page, style_text):
        log("⚠️  Style 标签可能未填", indent=2)
    if not _fill_advanced_description(page, desc_text):
        log("⚠️  Song description 可能未填", indent=2)

    if not _fill_advanced_lyrics(page, lyrics):
        shot = Path(__file__).parent / "debug_lyrics_fill.png"
        page.screenshot(path=str(shot))
        raise RuntimeError(f"歌词填写失败（contenteditable）。截图: {shot}")
    log("  ✓ 歌词已填入 Advanced 编辑器", indent=2)

    time.sleep(0.5)


def _fill_song_title(page: Page, title: str) -> bool:
    """Fill Suno's own 'Song Title (Optional)' input with our catalog title.

    Previously never called: Suno was left to auto-title every clip on its
    own (e.g. "Parking Lot Stars"), unrelated to our catalog's intended
    titles. That broke both title_hint-based generation detection and
    title-based download matching (download_by_titles / find_card_index_for_title),
    since neither could ever find a workspace card matching our title."""
    title = (title or "").strip()
    if not title:
        return False
    try:
        return bool(
            page.evaluate(
                """(text) => {
                const inputs = [...document.querySelectorAll('input')].filter(
                    i => i.offsetParent && i.placeholder === 'Song Title (Optional)'
                );
                const inp = inputs[0];
                if (!inp) return false;
                inp.focus();
                inp.click();
                const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
                d.set.call(inp, text);
                inp.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }));
                inp.dispatchEvent(new Event('change', { bubbles: true }));
                return (inp.value || '') === text;
            }""",
                title,
            )
        )
    except Exception:
        return False


def _set_full_song_duration(page: Page, seconds: int = 240) -> bool:
    """Suno Advanced: Custom duration in seconds (max 300). Default 240 = 4 min full song."""
    seconds = max(60, min(int(seconds), 300))
    ok = page.evaluate(
        """(sec) => {
        const custom = [...document.querySelectorAll('button')].find(
            e => (e.textContent || '').trim() === 'Custom'
        );
        custom?.click();
        const inp = document.querySelector('input[type=number][placeholder=Auto], input[type=number]');
        if (!inp) return false;
        inp.focus();
        inp.click();
        const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
        d.set.call(inp, String(sec));
        inp.dispatchEvent(new InputEvent('input', { bubbles: true }));
        inp.dispatchEvent(new Event('change', { bubbles: true }));
        return (inp.value || '') === String(sec);
    }""",
        seconds,
    )
    if ok:
        log(f"  ✓ 整首时长 Custom {seconds}s", indent=2)
    else:
        log(f"  ⚠️  未能设置 Custom 时长（目标 {seconds}s）", indent=2)
    return bool(ok)


def _detect_captcha(page: Page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                const blob = document.body?.innerText || '';
                if (/verify you are human|cloudflare/i.test(blob)) return true;
                if (document.querySelector(
                    'iframe[src*="challenges.cloudflare"], iframe[src*="turnstile"], [class*="cf-turnstile"], [id*="cf-turnstile"]'
                )) return true;
                for (const el of document.querySelectorAll('*')) {
                    const t = el.shadowRoot?.textContent || '';
                    if (/verify you are human/i.test(t)) return true;
                }
                return false;
            }"""
            )
        )
    except Exception:
        return False


def _assert_no_captcha(page: Page) -> None:
    for delay in (0.0, 1.5, 3.0):
        if delay:
            time.sleep(delay)
        if _detect_captcha(page):
            screenshot_path = Path(__file__).parent / "debug_captcha.png"
            page.screenshot(path=str(screenshot_path))
            raise RuntimeError(
                "Suno 弹出 Cloudflare 人机验证，歌曲未真正开始生成。"
                f"请用可见 Chrome 打开 suno.com/create 手动勾选 Verify 后重试。截图: {screenshot_path}"
            )


def _click_create_song(page: Page) -> bool:
    """Click Create; retry while the button is still disabled (React fill lag)."""
    for _attempt in range(8):
        for sel in (
            "button[aria-label='Create song']",
            "button[type='submit']:has-text('Create')",
            "button:has-text('Create')",
        ):
            try:
                btn = page.locator(sel).first
                btn.wait_for(state="visible", timeout=5000)
                # Custom buttons sometimes report disabled=false while aria-disabled=true
                aria_dis = (btn.get_attribute("aria-disabled") or "").lower()
                if aria_dis in ("true", "1") or not btn.is_enabled():
                    time.sleep(0.7)
                    continue
                btn.click(force=False)
                time.sleep(1.5)
                return True
            except Exception:
                continue
        # Nudge React: re-dispatch input on description field
        try:
            page.locator("textarea").first.press(" ")
            page.locator("textarea").first.press("Backspace")
        except Exception:
            pass
        time.sleep(0.7)
    return False


def submit_prompt(page: Page, entry: dict, *, submit_index: int = 0):
    """Navigate to /create (Simple mode), fill Song Description, click Create."""
    entry = _entry_for_submit(entry, submit_index)
    try:
        from lyrics_differentiation import assert_unique_entry

        assert_unique_entry(
            entry,
            context=f"{entry.get('category') or entry.get('title')}:submit#{submit_index}",
        )
    except ValueError as exc:
        raise RuntimeError(f"Lyrics differentiation blocked submit: {exc}") from exc
    log(f"  → 打开 /create …", indent=2)
    page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=60_000)
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    time.sleep(3)
    dismiss_suno_modals(page)
    use_advanced = bool((entry.get("lyrics") or "").strip()) and not bool(entry.get("no_vocals"))

    if use_advanced:
        _submit_custom_vocal(page, entry)
    elif entry.get("no_vocals"):
        dismiss_suno_modals(page)
        _submit_instrumental_advanced(page, entry)
    else:
        _ensure_create_mode(page, advanced=False)

        # Simple mode: merge style into the description so one field covers everything
        full_desc = entry["prompt"]
        if entry.get("style"):
            full_desc = f"{entry['style']}. {full_desc}"

        # ── Find Song Description textarea ────────────────────────────────────────
        found = False
        desc_locators = [
            page.get_by_placeholder(re.compile(r"song|music|about", re.I)),
            page.locator("textarea[placeholder*='song' i]"),
            page.locator("textarea[placeholder*='Song' i]"),
            page.locator("div:has-text('Song Description') textarea").first,
            page.locator("textarea").nth(0),
        ]
        for loc in desc_locators:
            try:
                el = loc.first if hasattr(loc, "first") else loc
                el.wait_for(state="visible", timeout=4000)
                el.click(timeout=4000)
                try:
                    el.fill("")
                except Exception:
                    page.keyboard.press("Meta+a")
                    page.keyboard.press("Backspace")
                el.fill(full_desc)
                val = el.input_value(timeout=2000)
                if len(val or "") > 20:
                    found = True
                    break
                el.click()
                page.keyboard.press("Meta+a")
                page.keyboard.insert_text(full_desc)
                val = el.input_value(timeout=2000)
                if len(val or "") > 20:
                    found = True
                    break
            except Exception:
                continue

        if not found:
            found = page.evaluate("""(text) => {
                const all = Array.from(document.querySelectorAll('textarea'));
                for (const ta of all) {
                    if (ta.getAttribute('data-testid') === 'lyrics-textarea') continue;
                    const ph = (ta.placeholder || '').toLowerCase();
                    if (ph.includes('search') || ph.includes('exclude') || ph.includes('enhance')) continue;
                    if ((ta.placeholder.match(/,/g) || []).length >= 3) continue;
                    if (ta.offsetParent === null) continue;
                    ta.focus(); ta.click();
                    const proto = window.HTMLTextAreaElement.prototype;
                    const desc = Object.getOwnPropertyDescriptor(proto, 'value');
                    desc.set.call(ta, text);
                    ta.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }));
                    ta.dispatchEvent(new Event('change', { bubbles: true }));
                    return (ta.value || '').length > 20;
                }
                return false;
            }""", full_desc)

        if not found:
            screenshot_path = Path(__file__).parent / "debug_screenshot.png"
            page.screenshot(path=str(screenshot_path))
            raise RuntimeError(f"找不到 Song Description 输入框。截图: {screenshot_path}")

        time.sleep(1.0)

    if entry.get("title") and not _fill_song_title(page, entry["title"]):
        log("⚠️  Song Title 字段可能未填", indent=2)

    # ── Instrumental toggle (exact aria-label from DOM inspection) ────────────
    try:
        btn = page.locator(
            "button[aria-label='Check this to generate an instrumental only song']"
        ).first
        btn.wait_for(state="visible", timeout=4000)
        pressed = (btn.get_attribute("aria-pressed") or "").lower() == "true"
        cls     = btn.get_attribute("class") or ""
        is_on   = pressed or "active" in cls.lower()
        want_instrumental = bool(entry.get("no_vocals", True))
        if want_instrumental and not is_on:
            btn.click()
            time.sleep(0.3)
        elif not want_instrumental and is_on:
            btn.click()
            time.sleep(0.3)
    except Exception:
        if entry.get("no_vocals", True):
            try:
                page.locator("button:has-text('Instrumental')").first.click(timeout=3000)
            except Exception:
                pass

    # ── Create button ───────────────────────────────────────────────────────
    duration_sec = int(entry.get("duration_sec") or 240)
    _set_full_song_duration(page, duration_sec)

    if not _click_create_song(page):
        screenshot_path = Path(__file__).parent / "debug_screenshot.png"
        page.screenshot(path=str(screenshot_path))
        raise RuntimeError(f"Create 按钮不可点击（可能仍在 Audio 模式或表单未填完）。截图: {screenshot_path}")

    time.sleep(1.0)
    _assert_no_captcha(page)

    log(f"✅  已提交: [{entry['category']}]", indent=1)


def _submit_instrumental_advanced(page: Page, entry: dict) -> None:
    """Advanced mode instrumental: style + description, no lyrics, instrumental ON."""
    if not _ensure_create_mode(page, advanced=True):
        raise RuntimeError("无法进入 Advanced 模式（instrumental）")

    style_text = ", ".join(
        s
        for s in (
            entry.get("style") or "",
            entry.get("prompt") or "",
            "instrumental only",
            "melodic lead required",
            "NOT drums-only",
            "NOT phonk",
        )
        if s
    )
    desc_text = entry.get("prompt") or entry.get("style") or ""
    _fill_advanced_style(page, style_text)
    _fill_advanced_description(page, desc_text)

    # Instrumental ON for no-vocal tracks
    try:
        btn = page.locator(
            "button[aria-label='Check this to generate an instrumental only song']"
        ).first
        pressed = (btn.get_attribute("aria-pressed") or "").lower() == "true"
        cls = (btn.get_attribute("class") or "").lower()
        if not (pressed or "active" in cls):
            page.evaluate(
                "(s) => document.querySelector(s)?.click()",
                "button[aria-label='Check this to generate an instrumental only song']",
            )
            time.sleep(0.4)
            log("  ✓ 已开启 Instrumental", indent=2)
    except Exception:
        pass

    dismiss_suno_modals(page)
    time.sleep(0.5)

# ── Wait for generation ───────────────────────────────────────────────────────
def wait_for_generation(
    page: Page,
    wait_sec: int,
    *,
    session: SunoSession | None = None,
    min_clips: int = 0,
    baseline_clips: int = 0,
    baseline_titles: list[str] | None = None,
    baseline_ids: list[str] | None = None,
    title_hint: str = "",
) -> bool:
    """
    NOTE on baseline_clips / workspace_clip_count: that count is the number
    of clip rows *rendered on the current (paginated) workspace page*, not
    the account's total clip count. Once the account has more clips than one
    page holds (true here: ~943 clips vs. a ~16-20 row page), the page's
    rendered row count stays roughly constant no matter how many new clips
    get created — new clips just push old rows off the bottom of the same
    page. So `workspace_clip_count(page) >= baseline_clips + min_clips` can
    structurally never become true and must not be the primary signal; it is
    kept below only as a last-ditch fallback for small/empty workspaces.
    The real signal is `baseline_ids`: a set-diff of stable /song/<id> hrefs
    for the top rows (newest-first), which is correct regardless of how many
    total clips exist or how the page renders.
    """
    label = f"（需新增 {min_clips} 首）" if min_clips else ""
    log(f"⏳  等待生成完成（最长 {wait_sec}s{label}）…", indent=1)
    deadline = time.time() + wait_sec
    last_ping = 0.0
    target_total = baseline_clips + min_clips if min_clips > 0 else 0
    base_titles = set(baseline_titles or [])
    base_ids = set(baseline_ids or [])
    hint = title_hint.strip().lower()
    while time.time() < deadline:
        if session is not None:
            try:
                if page.is_closed():
                    log("⚠️  等待期间浏览器关闭，尝试恢复 …", indent=1)
                    page = session.ensure_page()
            except Exception:
                page = session.ensure_page()
        now = time.time()
        if now - last_ping >= 60:
            # Force a real re-fetch (goto /create + reload-on-stale) rather than a
            # no-op keepalive. The workspace list is Suno's own client state — a
            # long-lived automated tab (no real mouse/focus activity) can have its
            # live-update subscription throttled by the page's own visibility/idle
            # heuristics, so DOM queries on the same untouched page can silently
            # keep returning the pre-submission snapshot even after real songs
            # finish generating server-side. A periodic prepare_workspace() forces
            # a fresh navigation + reload fallback, which sidesteps that staleness
            # regardless of its exact cause.
            try:
                prepare_workspace(page, wait_sec=5)
                last_ping = now
            except Exception:
                if session is not None:
                    page = session.ensure_page()
                    last_ping = now
        try:
            current_ids = workspace_top_clip_ids(page, max(24, min_clips * 2 or 24))
            new_ids = [i for i in current_ids if i not in base_ids]
            current_titles = workspace_top_titles(page)
            new_titles = [t for t in current_titles if t not in base_titles]
            # Suno's workspace list only renders ~16 rows without scrolling
            # further (measured live via a standalone probe: exactly 16,
            # unchanged after forcing a scroll-to-bottom on the matched
            # scroller). That means min_clips (the round size) MUST stay
            # safely under that render cap, or "all min_clips new ids
            # visible at once" can never become true even after every song
            # finishes generating — this is why round sizes of 20 hung for
            # the full timeout every time. Given round sizes are now capped
            # at MAX_SAFE_ROUND (see chunk_size clamp below), requiring the
            # full count here is correct and safe again — do NOT loosen
            # this to "any new_ids", since firing early would make the round
            # loop abandon most of an in-flight round as orphaned duplicate
            # submissions next round (same content re-submitted under new
            # variant indices), which wastes far more of the promo window
            # than waiting the extra time to detect the real full round.
            if current_ids and new_ids and (min_clips <= 0 or len(new_ids) >= min_clips):
                log(f"✅  检测到新 clip（id diff）: {len(new_ids)} 首", indent=1)
                break_inner = True
            elif new_titles and (min_clips <= 0 or len(new_titles) >= min_clips):
                log(f"✅  检测到新 clip: {new_titles[:3]}", indent=1)
                break_inner = True
            elif hint and any(hint in t.lower() for t in current_titles):
                log(f"✅  检测到标题含「{title_hint}」的新歌。", indent=1)
                break_inner = True
            elif min_clips > 0 and not current_ids:
                # workspace_top_clip_ids found no /song/<id> anchors at all
                # (e.g. page markup changed) — fall back to the old
                # page-render-count check as a last resort. This is known
                # to be unreliable once the account has more clips than one
                # page renders (see docstring), so it's a fallback only.
                n_ready = workspace_clip_count(page)
                if n_ready >= target_total:
                    break_inner = True
                else:
                    break_inner = False
            elif min_clips > 0:
                # ids/titles were readable but no match yet — keep waiting,
                # do NOT fall through to the single-clip "ready" check below.
                break_inner = False
            else:
                ready = page.locator(
                    "button[aria-label='Publish clip'], "
                    "button[aria-label='Remix clip'], "
                    "button[aria-label*='Play'], "
                    "audio"
                ).first
                break_inner = ready.is_visible(timeout=3000)
            if break_inner:
                # Wait until top cards finish generating before download.
                gen_deadline = min(deadline, time.time() + 300)
                while time.time() < gen_deadline:
                    busy = workspace_generating_at_top(page, min(min_clips or 2, 4))
                    if busy == 0:
                        log("✅  新歌生成完成，可以下载。", indent=1)
                        time.sleep(2)
                        return True
                    time.sleep(5)
                log(f"⚠️  新歌仍在生成中（{busy} 首 loading），稍后重试下载。", indent=1)
                return True
        except Exception:
            if session is not None:
                try:
                    if page.is_closed():
                        page = session.ensure_page()
                except Exception:
                    page = session.ensure_page()
        time.sleep(5)
    log(f"⚠️  等待 {wait_sec}s 超时，跳过下载（未检测到新歌）。", indent=1)
    return False

# ── Download ──────────────────────────────────────────────────────────────────
def _save_download(page: Page, trigger_fn, filename_hint: str = "") -> Path | None:
    """Call trigger_fn inside expect_download context. Returns saved path or None."""
    try:
        with page.expect_download(timeout=40_000) as dl_info:
            trigger_fn()
        dl   = dl_info.value
        name = dl.suggested_filename or filename_hint or "suno_download"
        dest = INBOX_DIR / name
        if dest.exists():
            stem, ext = dest.stem, dest.suffix
            dest = INBOX_DIR / f"{stem}_{int(time.time())}{ext}"
        dl.save_as(str(dest))
        return dest
    except Exception:
        return None

def _close_menu(page: Page):
    try:
        page.keyboard.press("Escape")
        time.sleep(0.3)
    except Exception:
        pass

def _scroll_workspace_top(page: Page):
    scroll_workspace_top(page)


def _download_one_card(page: Page, card_index: int) -> Path | None:
    # Every exit path MUST close the menu before returning. A prior bug let
    # the two early "return None" branches below skip cleanup entirely (a
    # bare `return` inside a try with no `finally` exits immediately,
    # never reaching the _close_menu() that used to sit only after the
    # try/except) -- one failed card left its "More options" menu open,
    # which then broke every subsequent card in the same round (observed
    # live: card indices 8/6/4/2/0 all failing in a cascade after the
    # first real failure). `finally` guarantees this can't regress again.
    _close_menu(page)
    try:
        if not click_more_options(page, card_index):
            log(f"      无法打开 ⋯ 菜单 (card {card_index})", indent=3)
            return None
        # NOTE: click_more_options() already waited for "Download" text to
        # become visible before returning True (its own internal check).
        # This used to add ANOTHER 0.8s sleep here before hover_download_menu
        # re-searched for the same "Download" text a second time -- live
        # testing showed that gap is enough for the context menu to have
        # auto-dismissed by the second lookup (click_more_options succeeds,
        # then hover_download_menu immediately after fails to find the same
        # text that was visible a moment ago). Go straight into clicking it
        # while it's confirmed present, instead of re-confirming from scratch.
        if not hover_download_menu(page):
            log(f"      找不到 Download (card {card_index})", indent=3)
            return None

        def _trigger():
            if not click_download_format(page):
                raise RuntimeError("no format button")

        dl_path = _save_download(page, _trigger)
        return dl_path
    except Exception as e:
        log(f"      download error (card {card_index}): {e}", indent=3)
        return None
    finally:
        _close_menu(page)

def _next_page(page: Page) -> bool:
    """Click Next page in Workspace panel. Returns True if successful."""
    try:
        btn = page.locator("button[aria-label='Next page']").first
        btn.wait_for(state="visible", timeout=4000)
        if btn.is_disabled():
            return False
        btn.click()
        time.sleep(2)
        scroll_workspace_top(page)
        time.sleep(1)
        log("  📄  翻到下一页", indent=2)
        return workspace_clip_count(page) > 0
    except Exception:
        return False

def download_and_classify(page: Page, category: str, n: int) -> list[Path]:
    """Navigate to Library, download n most recent songs with auto-pagination."""
    log(f"📥  下载最新 {n} 首 → {category}/ …", indent=1)

    # ── 不重新导航：提交 prompt 后本来就在 /create，直接等 workspace 渲染 ──
    def _wait_for_clips(timeout_ms: int) -> bool:
        try:
            page.wait_for_selector("[data-testid='clip-row']", timeout=timeout_ms)
            return True
        except Exception:
            return False

    n_clips = workspace_clip_count(page)
    if n_clips == 0:
        log("⚠️  workspace 无歌曲卡，重新准备 …", indent=2)
        n_clips = prepare_workspace(page, wait_sec=40)
        if n_clips == 0:
            screenshot_path = Path(__file__).parent / "debug_download.png"
            page.screenshot(path=str(screenshot_path))
            log(f"⚠️  仍未检测到歌曲卡，截图: {screenshot_path}", indent=2)
            return []

    _scroll_workspace_top(page)
    time.sleep(2)

    saved: list[Path] = []
    cat_dir = category_dir(category)
    md5_index = scan_md5_index(LIBRARY_ROOT)
    known_hashes = set(md5_index.keys())
    page_card = 0
    max_attempts = max(n * 8, 32)
    attempts = 0

    while len(saved) < n and attempts < max_attempts:
        attempts += 1
        log(f"  下载第 {len(saved)+1}/{n} 首 (page_card={page_card}) …", indent=2)
        inbox_path = _download_one_card(page, page_card)

        if inbox_path and inbox_path.exists():
            try:
                digest = _file_md5(inbox_path)
            except OSError:
                digest = ""
            if digest and digest in known_hashes:
                prior = md5_index.get(digest)
                log(
                    f"      ⏭️  全局重复 MD5，丢弃: {inbox_path.name}"
                    f" (已有 {prior.name if prior else '?'})",
                    indent=3,
                )
                inbox_path.unlink(missing_ok=True)
                page_card += 1
                continue
            ext = inbox_path.suffix.lower()
            seq = count_existing(category) + 1
            dest = cat_dir / f"{category}_{seq:03d}{ext}"
            shutil.move(str(inbox_path), str(dest))
            if digest:
                known_hashes.add(digest)
                md5_index[digest] = dest
            log(f"✅  {dest.name}", indent=3)
            saved.append(dest)
            page_card += 1
        else:
            log(f"⚠️  失败，尝试翻页 …", indent=3)
            if _next_page(page):
                page_card = 0
            else:
                log("⚠️  已到最后一页，停止下载。", indent=3)
                break

    if saved:
        try:
            save_ledger(LIBRARY_ROOT)
        except Exception:
            pass
    if len(saved) < n:
        log(f"⚠️  仅下载 {len(saved)}/{n} 首（其余为重复或下载失败）", indent=2)

    return saved


def _pending_manifest_titles(entry: dict, existing: int) -> list[str]:
    titles: list[str] = []
    for variant in entry.get("prompt_variants") or []:
        if isinstance(variant, dict) and variant.get("title"):
            titles.append(str(variant["title"]).strip())
        elif isinstance(variant, str):
            continue
    if not titles and entry.get("title"):
        titles.append(str(entry["title"]).strip())
    if existing <= 0:
        return titles
    return titles[existing:] if existing < len(titles) else []


def download_by_titles(page: Page, category: str, titles: list[str]) -> list[Path]:
    """Download workspace clips that match manifest titles (not blind top-N)."""
    if not titles:
        return []

    log(f"📥  按标题下载 {len(titles)} 首 → {category}/ …", indent=1)
    prepare_workspace(page, wait_sec=30)
    _scroll_workspace_top(page)
    time.sleep(2)

    saved: list[Path] = []
    cat_dir = category_dir(category)
    md5_index = scan_md5_index(LIBRARY_ROOT)
    known_hashes = set(md5_index.keys())

    for title in titles:
        log(f"  匹配标题: {title!r} …", indent=2)
        card_index = find_card_index_for_title(page, title, scan=60)
        if card_index is None:
            log(f"  ⚠️  workspace 未找到标题，跳过: {title}", indent=2)
            continue

        inbox_path = _download_one_card(page, card_index)
        if not inbox_path or not inbox_path.exists():
            log(f"  ⚠️  下载失败: {title}", indent=2)
            continue

        try:
            digest = _file_md5(inbox_path)
        except OSError:
            digest = ""
        if digest and digest in known_hashes:
            prior = md5_index.get(digest)
            log(
                f"      ⏭️  全局重复 MD5，丢弃: {inbox_path.name}"
                f" (已有 {prior.name if prior else '?'})",
                indent=3,
            )
            inbox_path.unlink(missing_ok=True)
            continue

        ext = inbox_path.suffix.lower()
        seq = count_existing(category) + 1
        dest = cat_dir / f"{category}_{seq:03d}{ext}"
        shutil.move(str(inbox_path), str(dest))
        if digest:
            known_hashes.add(digest)
            md5_index[digest] = dest
        log(f"✅  {dest.name} ← {title}", indent=3)
        saved.append(dest)

    if saved:
        try:
            save_ledger(LIBRARY_ROOT)
        except Exception:
            pass
    if len(saved) < len(titles):
        log(f"⚠️  标题匹配仅下载 {len(saved)}/{len(titles)} 首", indent=2)
    return saved

# ── Mode handlers ─────────────────────────────────────────────────────────────
def _run_single(page: Page, entry: dict, stats: dict, is_last: bool):
    """One-shot mode: submit once, download n_songs."""
    cat = entry["category"]
    submit_prompt(page, entry, submit_index=0)
    stats["submitted"] += 1
    if not wait_for_generation(page, wait_sec=entry.get("wait_sec", 130)):
        log("❌  未检测到生成，跳过下载。", indent=1)
        return
    files = download_and_classify(page, cat, n=entry.get("n_songs", 2))
    stats["downloaded"] += len(files)
    if not is_last:
        log(f"💤  冷却 {BETWEEN_PROMPTS_COOLDOWN}s …", indent=1)
        time.sleep(BETWEEN_PROMPTS_COOLDOWN)

def _target_progress(entry: dict) -> tuple[int, int, int, int]:
    """Return target, existing, needed, submits_needed for a target-mode entry."""
    target = entry["target"]
    n_per_submit = entry.get("n_songs", 2)
    existing = count_existing(entry["category"])
    if existing >= target:
        return target, existing, 0, 0
    needed = target - existing
    submits_needed = -(-needed // n_per_submit)
    return target, existing, needed, submits_needed


def _submit_target_prompts(page: Page, entry: dict, stats: dict) -> int:
    """Phase 1 only. Returns number of prompts submitted."""
    cat = entry["category"]
    target, existing, needed, submits_needed = _target_progress(entry)
    if needed <= 0:
        log(f"✅  [{cat}] 已有 {existing}/{target} 首，跳过提交。")
        return 0

    submit_gap = entry.get("submit_gap", 8)
    variant_offset = existing  # resume: continue from next prompt_variants slot
    log(f"🎯  [{cat}] 提交 {submits_needed} 个 prompt（{existing}/{target} 已有）")
    for s in range(submits_needed):
        submit_index = variant_offset + s
        log(f"  提交 {s+1}/{submits_needed} …", indent=2)
        try:
            if entry.get("prompt_variants"):
                log(
                    f"    变体 {(submit_index % len(entry['prompt_variants'])) + 1}/"
                    f"{len(entry['prompt_variants'])}",
                    indent=3,
                )
            submit_prompt(page, entry, submit_index=submit_index)
            stats["submitted"] += 1
        except Exception as e:
            log(f"  ❌ 提交失败: {e}", indent=2)
            stats["failed"] += 1
        if s < submits_needed - 1:
            time.sleep(submit_gap)
    return submits_needed


def _download_target_songs(
    page: Page,
    entry: dict,
    stats: dict,
    *,
    session: SunoSession | None = None,
    prefer_api: bool = False,
) -> int:
    """Phase 3 only. Returns number of files saved."""
    cat = entry["category"]
    target, existing, needed, _ = _target_progress(entry)
    if needed <= 0:
        log(f"✅  [{cat}] 已有 {existing}/{target} 首，跳过下载。")
        return 0

    if session is not None:
        page = session.ensure_page()

    log(f"📥  [{cat}] 下载 {needed} 首（{existing}/{target} 已有）")
    files: list[Path] = []
    ui_only = _env_flag("SUNO_UI_ONLY", default=True)
    prefer_api_dl = _env_flag("SUNO_PREFER_API_DOWNLOAD", default=False)

    if prefer_api and prefer_api_dl and not ui_only and session is not None:
        try:
            from suno_api_download import download_by_manifest

            prepare_workspace(page, wait_sec=20)
            files = download_by_manifest(
                page,
                session.ctx.request,
                category=cat,
                entry=entry,
                needed=needed,
                existing=existing,
                library_root=LIBRARY_ROOT,
                log_fn=log,
            )
        except Exception as exc:
            log(f"⚠️  API 下载失败: {exc}", indent=1)

    if len(files) < needed:
        try:
            prepare_workspace(page, wait_sec=60)
            pending_titles = _pending_manifest_titles(entry, existing)
            ui_files: list[Path] = []
            if pending_titles:
                ui_files = download_by_titles(page, cat, pending_titles[:needed])
            remaining = needed - len(files) - len(ui_files)
            if remaining > 0:
                # Suno's own auto-title often ignores our manifest title (it derives
                # one from the lyrics instead), so exact-title matching can legitimately
                # find 0 even though generation succeeded. Fall back to grabbing the
                # most recent N workspace clips instead of leaving them undownloaded.
                if pending_titles:
                    log(
                        f"⚠️  标题匹配仅命中 {len(ui_files)}/{len(pending_titles[:needed])}，"
                        f"回退按最新 {remaining} 首下载 …",
                        indent=1,
                    )
                ui_files.extend(download_and_classify(page, cat, n=remaining))
            files.extend(ui_files)
        except Exception as e:
            if session is not None and "closed" in str(e).lower():
                log("⚠️  下载时浏览器关闭，恢复后重试 …", indent=1)
                page = session.ensure_page()
                prepare_workspace(page, wait_sec=60)
                pending_titles = _pending_manifest_titles(entry, existing)
                if pending_titles:
                    ui_files = download_by_titles(page, cat, pending_titles[:needed])
                else:
                    ui_files = download_and_classify(page, cat, n=needed - len(files))
                files.extend(ui_files)
            elif len(files) == 0:
                raise

    if (
        len(files) < needed
        and session is not None
        and not prefer_api
        and prefer_api_dl
        and not ui_only
    ):
        try:
            from suno_api_download import download_by_manifest

            log(f"⚠️  UI 仅下载 {len(files)}/{needed}，尝试 API 按标题匹配 …", indent=1)
            api_files = download_by_manifest(
                page,
                session.ctx.request,
                category=cat,
                entry=entry,
                needed=needed - len(files),
                existing=existing + len(files),
                library_root=LIBRARY_ROOT,
                log_fn=log,
            )
            files.extend(api_files)
        except Exception as exc:
            log(f"⚠️  API 回退失败: {exc}", indent=1)

    stats["downloaded"] += len(files)
    return len(files)


def _run_bulk_submit(
    page: Page,
    entries: list[dict],
    stats: dict,
    *,
    final_wait_sec: int,
    skip_wait: bool = False,
):
    """Submit all target entries once, then wait a single shared generation window."""
    total_submits = 0
    log(f"\n{'═'*54}")
    log("  批量提交模式：全部 prompt 一次提交完毕后再统一等待")
    log(f"{'═'*54}")

    for i, entry in enumerate(entries, 1):
        cat = entry["category"]
        log(f"\n── 提交专辑 [{i}/{len(entries)}] {cat} ──")
        total_submits += _submit_target_prompts(page, entry, stats)

    if total_submits == 0:
        log("\n✅  所有专辑均已达标，无需提交。")
        return

    if skip_wait:
        log(f"\n🚀  已提交 {total_submits} 个 prompt，跳过等待（Suno 后台排队生成）。")
        return

    total_wait = final_wait_sec + max(0, total_submits - 5) * 12
    log(f"\n── 统一等待生成：{total_wait}s（共提交 {total_submits} 个 prompt）──")
    if not wait_for_generation(page, wait_sec=total_wait):
        log("❌  批量等待超时，跳过统一下载。", indent=1)
        return


def _run_target(
    session: SunoSession,
    entry: dict,
    stats: dict,
    *,
    submit_only: bool = False,
    download_only: bool = False,
    skip_wait: bool = False,
    placeholder_on_quota: bool = False,
):
    """
    Target mode — 三阶段（或分批：提交 chunk → 等待 → 下载，循环）。
    """
    cat = entry["category"]
    page = session.page
    chunk_size = int(entry.get("chunk_size") or 0)

    if chunk_size > 0 and not download_only:
        stuck_rounds = 0
        while True:
            target, existing, needed, _ = _target_progress(entry)
            if needed <= 0:
                log(f"✅  [{cat}] 目标达成 {existing}/{target} 首，跳过。")
                return

            # Suno's workspace list renders ~16 rows max (measured live) —
            # a round bigger than that can never be confirmed fully generated,
            # so clamp regardless of what the catalog file requests.
            # Empirically, 12 wasn't safe either: Suno generates ~1.3
            # audio variants per submission on average, so 12 submissions
            # can produce ~16 rows and exactly saturate the render cap with
            # zero margin -- the earliest-submitted (oldest, thus lowest in
            # the newest-first list) titles get pushed out of the scannable
            # window before download_by_titles gets to them (confirmed live:
            # a 12-song round lost exactly its 4 earliest submissions). Use a
            # round size with real headroom against that multiplier.
            MAX_SAFE_ROUND = 6
            round_n = min(chunk_size, needed, MAX_SAFE_ROUND)
            wait_sec = entry.get("wait_sec", 240) + max(0, round_n - 3) * 20
            submit_gap = entry.get("submit_gap", 8)
            batch_delay = entry.get("batch_delay", 45)

            log(f"🔄  [{cat}] 分批 {round_n} 首 | 进度 {existing}/{target}")
            if not submit_only:
                log(f"      提交 {round_n} → 等 ≤{wait_sec}s → 下载 {round_n} 首", indent=1)

            page = session.ensure_page()
            prepare_workspace(page, wait_sec=15)

            log(f"\n  ── 分批提交 {round_n} 个 prompt ──")
            baseline_clips = workspace_clip_count(page)
            baseline_titles = workspace_top_titles(page)
            baseline_ids = workspace_top_clip_ids(page, max(24, round_n * 2))
            variant_offset = existing
            for s in range(round_n):
                submit_index = variant_offset + s
                log(f"  提交 {s+1}/{round_n} …", indent=2)
                try:
                    if entry.get("prompt_variants"):
                        log(
                            f"    变体 {(submit_index % len(entry['prompt_variants'])) + 1}/"
                            f"{len(entry['prompt_variants'])}",
                            indent=3,
                        )
                    submit_prompt(page, entry, submit_index=submit_index)
                    stats["submitted"] += 1
                except Exception as e:
                    log(f"  ❌ 提交失败: {e}", indent=2)
                    stats["failed"] += 1
                if s < round_n - 1:
                    time.sleep(submit_gap)

            if submit_only:
                return

            log(f"\n  ── 等待本批生成（≤{wait_sec}s）──")
            ready = wait_for_generation(
                page,
                wait_sec=wait_sec,
                session=session,
                min_clips=round_n,
                baseline_clips=baseline_clips,
                baseline_titles=baseline_titles,
                baseline_ids=baseline_ids,
                title_hint=str(entry.get("title") or ""),
            )

            if not ready:
                stuck_rounds += 1
                log(f"  ❌  本批未检测到新歌，跳过下载（连续 {stuck_rounds}/3）", indent=1)
            else:
                log(f"\n  ── 下载本批 {round_n} 首 ──")
                try:
                    log(f"📥  [{cat}] 下载 {round_n} 首（{existing}/{target} 已有）")
                    page = session.ensure_page()
                    prepare_workspace(page, wait_sec=30)
                    pending = _pending_manifest_titles(entry, existing)[:round_n]
                    if pending:
                        files = download_by_titles(page, cat, pending)
                        remaining = round_n - len(files)
                        if remaining > 0:
                            # Title match can legitimately miss some (Suno may
                            # still auto-title a clip despite our Song Title
                            # fill) — fall back to "most recent N" for the
                            # shortfall instead of silently under-downloading.
                            log(
                                f"  ⚠️  标题匹配仅命中 {len(files)}/{round_n}，"
                                f"回退按最新 {remaining} 首下载 …",
                                indent=1,
                            )
                            files.extend(download_and_classify(page, cat, n=remaining))
                    else:
                        files = download_and_classify(page, cat, n=round_n)
                    if len(files) < round_n:
                        log(
                            f"  ⚠️  UI 下载 {len(files)}/{round_n}，页面模式不重试 API",
                            indent=1,
                        )
                        if placeholder_on_quota:
                            missing = round_n - len(files)
                            log(
                                f"  🧩  --placeholder-on-quota：写入 {missing} 个占位文件，"
                                f"让生成继续推进（真实音频稍后用 suno_studio_harvest.py 补下载）",
                                indent=1,
                            )
                            cat_dir = resolve_category_dir(LIBRARY_ROOT, cat)
                            cat_dir.mkdir(parents=True, exist_ok=True)
                            for _ in range(missing):
                                seq = count_existing(cat) + 1
                                ph = cat_dir / f"{cat}_{seq:03d}.m4a"
                                ph.write_bytes(b"PLACEHOLDER_PENDING_STUDIO_HARVEST")
                                files.append(ph)
                    stats["downloaded"] += len(files)
                except Exception as e:
                    log(f"❌  [{cat}] 下载出错: {e}", indent=1)
                    if placeholder_on_quota:
                        log(
                            f"  🧩  --placeholder-on-quota：写入 {round_n} 个占位文件，让生成继续推进",
                            indent=1,
                        )
                        cat_dir = resolve_category_dir(LIBRARY_ROOT, cat)
                        cat_dir.mkdir(parents=True, exist_ok=True)
                        for _ in range(round_n):
                            seq = count_existing(cat) + 1
                            ph = cat_dir / f"{cat}_{seq:03d}.m4a"
                            ph.write_bytes(b"PLACEHOLDER_PENDING_STUDIO_HARVEST")
                        stats["downloaded"] += round_n
                    else:
                        stats["failed"] += 1

            final = count_existing(cat)
            log(f"  本批完成：{final}/{target} 首", indent=1)
            if final <= existing:
                if ready:
                    stuck_rounds += 1
                log(f"  ⚠️  本轮无新增（连续 {stuck_rounds}/3）", indent=1)
                if stuck_rounds >= 3:
                    log(
                        f"❌  [{cat}] 下载连续失败，停止重试（请手动 suno_download_pending.py 或 --download-only）",
                        indent=1,
                    )
                    return
            else:
                stuck_rounds = 0
                sync_holiday_playlist(session, cat)
            if batch_delay > 0 and final < target:
                log(f"  💤  批次间隔 {batch_delay}s …", indent=1)
                time.sleep(batch_delay)
        return

    target, existing, needed, submits_needed = _target_progress(entry)
    if needed <= 0:
        log(f"✅  [{cat}] 已有 {existing}/{target} 首，目标达成，跳过。")
        return

    wait_sec = int(entry.get("wait_sec", 140))
    submit_gap = int(entry.get("submit_gap", 10))
    total_wait = wait_sec + max(0, submits_needed - 1) * submit_gap + 45

    log(f"🎯  [{cat}] 目标 {target} 首 | 当前 {existing} 首 | 还需 {needed} 首")
    if download_only:
        log(f"    仅下载 {needed} 首", indent=1)
    elif submit_only:
        if skip_wait:
            log(f"    提交 {submits_needed} 个 prompt → 不等待 → 不下载", indent=1)
        else:
            log(f"    提交 {submits_needed} 个 prompt → 等 {total_wait}s → 不下载", indent=1)
    else:
        log(
            f"    提交 {submits_needed} 个 prompt → 等 {total_wait}s → 下载 {needed} 首",
            indent=1,
        )

    if not download_only:
        prepare_workspace(page, wait_sec=15)
        baseline_clips = workspace_clip_count(page)
        baseline_titles = workspace_top_titles(page)
        baseline_ids = workspace_top_clip_ids(page, max(24, needed * 2))
        log(f"\n  ── Phase 1/{2 if submit_only else 3}  提交 {submits_needed} 个 prompt ──")
        _submit_target_prompts(page, entry, stats)
        if skip_wait:
            log(f"\n  🚀  已提交 {submits_needed} 个 prompt，跳过等待（Suno 后台排队）", indent=1)
            ready = False
        else:
            log(f"\n  ── Phase 2/{2 if submit_only else 3}  等待生成（{total_wait}s）──")
            ready = wait_for_generation(
                page,
                wait_sec=total_wait,
                session=session,
                min_clips=needed,
                baseline_clips=baseline_clips,
                baseline_titles=baseline_titles,
                baseline_ids=baseline_ids,
                title_hint=str(entry.get("title") or ""),
            )
    else:
        ready = True

    if not submit_only:
        if not ready:
            log(f"❌  [{cat}] 生成未确认，跳过下载。", indent=1)
            stats["failed"] += 1
        else:
            phase = 3 if not download_only else 1
            log(f"\n  ── Phase {phase}/{phase}  下载 {needed} 首 ──")
            try:
                _download_target_songs(page, entry, stats, session=session, prefer_api=download_only)
            except Exception as e:
                log(f"❌  [{cat}] 下载出错: {e}", indent=1)
                stats["failed"] += 1

    final = count_existing(cat)
    log(f"\n✅  [{cat}] 完成！{final}/{target} 首", indent=1)

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    global LIBRARY_ROOT, INBOX_DIR

    from suno_env import apply_ui_defaults

    apply_ui_defaults()

    parser = argparse.ArgumentParser(description="Suno batch generate + download")
    parser.add_argument(
        "--only-category",
        help="Run only this category from the prompts file",
    )
    parser.add_argument(
        "--prompts-file",
        type=Path,
        default=None,
        help="JSON prompts file (default: suno_prompts.json next to this script)",
    )
    parser.add_argument(
        "--library-root",
        type=Path,
        default=None,
        help="Override output library root (default: stateverge_suno on SV_TRANSFER)",
    )
    parser.add_argument(
        "--no-wait-enter",
        action="store_true",
        help="Close browser without waiting for Enter (for automation)",
    )
    parser.add_argument(
        "--submit-only",
        action="store_true",
        help="Target mode: submit (+ wait) but do not download",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Target mode: download only, no submit/wait",
    )
    parser.add_argument(
        "--allow-download",
        action="store_true",
        help=(
            "Allow downloading songs from Suno. Without it the run is generate-only (implies --submit-only): "
            "downloads are limited, so the owner downloads only after confirming the song quality."
        ),
    )
    parser.add_argument(
        "--bulk-submit",
        action="store_true",
        help="Submit all target entries first, then one shared wait (implies --submit-only)",
    )
    parser.add_argument(
        "--no-generation-wait",
        action="store_true",
        help="Fire-and-forget: submit all prompts without waiting for Suno generation",
    )
    parser.add_argument(
        "--placeholder-on-quota",
        action="store_true",
        help=(
            "When generation is confirmed but the real download comes back "
            "empty (account is out of its monthly download quota), write "
            "tiny placeholder files instead of stalling on stuck_rounds. "
            "Lets the submit/generate loop advance through every category "
            "while the quota is exhausted. The real audio still exists on "
            "Suno's side and must be fetched afterward with "
            "suno_studio_harvest.py (which bypasses the quota via Studio's "
            "export-then-unlock path) using each category's titles from the "
            "prompts file -- it does not depend on these placeholders."
        ),
    )
    args = parser.parse_args()

    if args.submit_only and args.download_only:
        log("❌  --submit-only 与 --download-only 不能同时使用")
        sys.exit(1)
    if not args.allow_download:
        if args.download_only:
            log("❌  下载需要显式 --allow-download（下载次数有限，须主人确认歌曲质量后才下载）")
            sys.exit(1)
        if not args.submit_only:
            log("ℹ️  仅生成模式：不下载歌曲（需要下载请在主人确认质量后加 --allow-download）")
        args.submit_only = True
    if args.bulk_submit:
        args.submit_only = True
    if args.no_generation_wait:
        args.submit_only = True

    if args.library_root:
        LIBRARY_ROOT = args.library_root.expanduser().resolve()
        INBOX_DIR = LIBRARY_ROOT / "_inbox"
    ensure_dirs()

    prompts_path = (args.prompts_file or PROMPTS_FILE).expanduser().resolve()
    if not prompts_path.exists():
        log(f"❌  找不到 prompts 文件: {prompts_path}")
        sys.exit(1)

    prompts: list[dict] = json.loads(prompts_path.read_text(encoding="utf-8"))
    # Strip comment-only entries
    prompts = [e for e in prompts if "category" in e]

    if args.only_category:
        prompts = [e for e in prompts if e["category"] == args.only_category]
        if not prompts:
            log(f"❌  suno_prompts.json 中未找到分类: {args.only_category}")
            sys.exit(1)

    target_entries = [e for e in prompts if e.get("target", 0) > 0]
    single_entries = [e for e in prompts if e.get("target", 0) == 0]

    log("📋  任务清单：")
    for e in target_entries:
        existing = count_existing(e["category"])
        log(f"   [目标] {e['category']:<20} {existing:>3}/{e['target']} 首  "
            f"批次间隔 {e.get('batch_delay',300)}s", indent=1)
    for e in single_entries:
        log(f"   [单次] {e['category']}", indent=1)

    stats = {"submitted": 0, "downloaded": 0, "failed": 0}

    with sync_playwright() as p:
        session = SunoSession(p)

        # ── 目标模式先跑（rnb / sleep / spa）
        total_target = len(target_entries)
        if args.bulk_submit and target_entries:
            try:
                base_wait = max(e.get("wait_sec", 140) for e in target_entries)
                _run_bulk_submit(
                    session.page,
                    target_entries,
                    stats,
                    final_wait_sec=base_wait,
                    skip_wait=args.no_generation_wait,
                )
            except Exception as e:
                log(f"❌  批量提交严重错误: {e}")
                stats["failed"] += 1
        else:
            for i, entry in enumerate(target_entries, 1):
                cat = entry["category"]
                log(f"\n{'═'*54}")
                log(f"  目标任务 [{i}/{total_target}]：{cat}  →  {entry['target']} 首")
                log(f"{'═'*54}")
                try:
                    _run_target(
                        session,
                        entry,
                        stats,
                        submit_only=args.submit_only or args.no_generation_wait,
                        download_only=args.download_only,
                        skip_wait=args.no_generation_wait,
                        placeholder_on_quota=args.placeholder_on_quota,
                    )
                except Exception as e:
                    log(f"❌  [{cat}] 严重错误: {e}")
                    stats["failed"] += 1

        # ── 单次模式（原有 10 个分类）
        total_single = len(single_entries)
        for i, entry in enumerate(single_entries, 1):
            cat = entry["category"]
            log(f"\n── 单次 [{i}/{total_single}] {cat} ──────────────────────────────────")
            try:
                _run_single(session.page, entry, stats, is_last=(i == total_single))
            except Exception as e:
                log(f"❌  出错: {e}", indent=1)
                stats["failed"] += 1
                time.sleep(10)

        # ── 汇总
        log("\n" + "═" * 54)
        log("✅  全部完成！")
        log(f"   提交 prompt:  {stats['submitted']}")
        log(f"   下载歌曲:     {stats['downloaded']}")
        log(f"   失败次数:     {stats['failed']}")
        log(f"   文件位置:     {LIBRARY_ROOT}")
        log("═" * 54)

        # 目标分类最终进度
        if target_entries:
            log("\n  目标分类最终进度：")
            for e in target_entries:
                n = count_existing(e["category"])
                bar = "█" * (n * 20 // e["target"]) + "░" * (20 - n * 20 // e["target"])
                log(f"   {e['category']:<20} [{bar}] {n}/{e['target']}", indent=1)

        if not args.no_wait_enter and sys.stdin.isatty():
            input("\n按 Enter 关闭浏览器 … ")
        session.close()

    if target_entries and not args.no_generation_wait:
        incomplete = [
            e["category"]
            for e in target_entries
            if count_existing(e["category"]) < int(e.get("target") or 0)
        ]
        if incomplete:
            log(f"❌  未达标分类 ({len(incomplete)}): {', '.join(incomplete[:5])}"
                + (" …" if len(incomplete) > 5 else ""))
            sys.exit(1)


if __name__ == "__main__":
    main()
