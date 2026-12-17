"""Shared Suno /create workspace helpers for clip download automation."""
from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import Locator, Page

SUNO_CREATE = "https://suno.com/create"
MORE_OPTIONS = 'button[aria-label="More options"]'


def resolve_category_dir(library_root: Path | None, category: str) -> Path:
    default = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
    root = (library_root or default).expanduser().resolve()
    if root.name == category:
        return root
    parent_names = {
        "stateverge_suno",
        "stateverge_vocal_albums",
        "stateverge_vocal_v2",
        "stateverge_light",
        "suno",
        "music",
        "04_AUDIO",
        "04_audio",
    }
    if library_root is not None and root.name not in parent_names:
        return root
    return root / category


def infer_category_from_output_dir(output_dir: Path | None) -> str | None:
    if output_dir is None:
        return None
    name = output_dir.expanduser().resolve().name
    parent_names = {
        "stateverge_suno",
        "stateverge_vocal_albums",
        "stateverge_vocal_v2",
        "stateverge_light",
        "suno",
        "music",
        "04_AUDIO",
        "04_audio",
    }
    return name if name not in parent_names else None


def dismiss_restore_dialog(page: Page) -> None:
    for sel in (
        "button:has-text('取消')",
        "button:has-text('Cancel')",
        "button:has-text('不')",
    ):
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=1500):
                btn.click()
                time.sleep(0.5)
                return
        except Exception:
            pass


def dismiss_suno_modals(page: Page) -> None:
    """Close restore dialog, ToS banners, and other overlays that block Create."""
    dismiss_restore_dialog(page)
    for sel in (
        "button[aria-label='Close']",
        "button:has-text('Got it')",
        "button:has-text('OK')",
        "button:has-text('Accept')",
        "button:has-text('I agree')",
        "button:has-text('Dismiss')",
        "button:has-text('Continue')",
        "button:has-text('Skip')",
        "button:has-text('Not now')",
    ):
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=1200):
                btn.click()
                time.sleep(0.4)
        except Exception:
            pass
    try:
        page.keyboard.press("Escape")
        time.sleep(0.25)
    except Exception:
        pass
    try:
        page.evaluate(
            """() => {
            const dlg = document.querySelector('[role="dialog"]');
            if (!dlg) return;
            const txt = dlg.innerText || '';
            if (/lyricist|verify you are human/i.test(txt)) {
                const close = dlg.querySelector('button[aria-label="Close"]')
                    || [...dlg.querySelectorAll('button')].find(b => /close|skip|got it|×/i.test(b.textContent||''));
                close?.click();
            }
            const close = dlg.querySelector('button[aria-label="Close"], button svg')?.closest('button');
            close?.click();
        }"""
        )
    except Exception:
        pass


def _right_workspace_panel(page: Page) -> Locator:
    panels = page.locator("div[data-panel]")
    try:
        n = panels.count()
        best_idx = 0
        best_w = 0.0
        for i in range(n):
            box = panels.nth(i).bounding_box()
            if not box:
                continue
            w = float(box.get("width") or 0)
            pub = panels.nth(i).locator('button[aria-label="Publish clip"]').count()
            if pub > 0 and w > best_w:
                best_w = w
                best_idx = i
        if best_w > 400:
            return panels.nth(best_idx)
    except Exception:
        pass
    return page.locator("div[data-panel]").last


def _more_buttons(page: Page) -> Locator:
    panel = _right_workspace_panel(page)
    btns = panel.locator(MORE_OPTIONS)
    if btns.count() > 0:
        return btns
    return page.locator(MORE_OPTIONS)


# JS snippet shared by every workspace-panel reader below. `div[data-panel]`
# comes from a resizable-panels layout: the *left* Create form is ALSO a
# `data-panel` and can be >400px wide (confirmed 450px live), so picking
# "the widest panel >400px" (the old heuristic) can select the Create form
# instead of the actual clip list. The clip list is the only panel that ever
# contains a "Publish clip" button — anchor on that, matching
# `_right_workspace_panel()` in Python, instead of width alone.
_WORKSPACE_PANEL_JS = """
    const panels = [...document.querySelectorAll('div[data-panel]')]
      .filter(p => p.getBoundingClientRect().width > 400);
    const withPublish = panels.filter(p => p.querySelector('button[aria-label="Publish clip"]'));
    const pick = (withPublish.length ? withPublish : panels)
      .sort((a,b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width);
    return pick[0] || null;
"""


def scroll_workspace_top(page: Page) -> None:
    try:
        page.evaluate(
            """() => {
            const root = (() => {""" + _WORKSPACE_PANEL_JS + """})();
            if (!root) return;
            const s = root.querySelector('.clip-browser-list-scroller')
                || root.querySelector('[class*="clip-browser"]') || root;
            s.scrollTop = 0;
        }"""
        )
        time.sleep(0.5)
    except Exception:
        pass


def focus_my_workspace(page: Page) -> None:
    try:
        page.evaluate(
            """() => {
            const hit = [...document.querySelectorAll('span, button, a')].find(
                (e) => (e.textContent || '').trim() === 'My Workspace'
            );
            if (hit) hit.click();
        }"""
        )
        time.sleep(1.5)
    except Exception:
        pass


def workspace_clip_count(page: Page) -> int:
    try:
        return _more_buttons(page).count()
    except Exception:
        return 0


def workspace_top_titles(page: Page, n: int = 12) -> list[str]:
    """Titles from workspace clip cards (newest first), anchored on More options buttons."""
    try:
        return page.evaluate(
            """(n) => {
            const root = (() => {""" + _WORKSPACE_PANEL_JS + """})() || document.body;
            const btns = [...root.querySelectorAll('button[aria-label="More options"]')];
            const out = [];
            for (const btn of btns) {
                let card = btn.closest('[class*="clip"]') || btn.parentElement;
                for (let i = 0; i < 6 && card; i++) {
                    if (card.querySelector && card.querySelector('button[aria-label="More options"]') === btn) break;
                    card = card.parentElement;
                }
                if (!card) continue;
                const lines = (card.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                let title = '';
                for (const t of lines) {
                    if (/^v\\d/i.test(t)) continue;
                    if (/^\\d{1,2}:\\d{2}$/.test(t)) continue;
                    if (t === 'More options' || t === 'Publish' || t === 'Remix') continue;
                    title = t;
                    break;
                }
                if (title) out.push(title);
                if (out.length >= n) break;
            }
            return out;
        }""",
            n,
        )
    except Exception:
        return []


def workspace_top_clip_ids(page: Page, n: int = 24) -> list[str]:
    """Stable per-clip identifiers (from /song/<id> links), newest first.

    Unlike title text (which Suno can assign identically to more than one
    clip — e.g. two "Parking Lot Stars" variants of the same submission —
    the song id is unique, so a set-diff against a baseline correctly
    detects "N new clips" regardless of duplicate/auto-generated titles and
    regardless of how many total clips exist in the account (title/id based
    diffing does not depend on the workspace's rendered page size, unlike
    raw clip-count arithmetic)."""
    try:
        return page.evaluate(
            """(n) => {
            const root = (() => {""" + _WORKSPACE_PANEL_JS + """})() || document.body;
            const btns = [...root.querySelectorAll('button[aria-label="More options"]')];
            const out = [];
            for (const btn of btns) {
                let card = btn.closest('[class*="clip"]') || btn.parentElement;
                for (let i = 0; i < 6 && card; i++) {
                    if (card.querySelector && card.querySelector('button[aria-label="More options"]') === btn) break;
                    card = card.parentElement;
                }
                if (!card) continue;
                const a = card.querySelector('a[href*="/song/"]');
                const id = a ? a.getAttribute('href') : null;
                if (id) out.push(id);
                if (out.length >= n) break;
            }
            return out;
        }""",
            n,
        )
    except Exception:
        return []


def workspace_generating_at_top(page: Page, n: int = 4) -> int:
    """How many of the top N workspace cards still show a generating/loading state."""
    try:
        return page.evaluate(
            """(n) => {
            const root = (() => {""" + _WORKSPACE_PANEL_JS + """})() || document.body;
            const btns = [...root.querySelectorAll('button[aria-label="More options"]')].slice(0, n);
            let busy = 0;
            for (const btn of btns) {
                let card = btn.closest('[class*="clip"]') || btn.parentElement;
                for (let i = 0; i < 8 && card; i++) {
                    if (card.querySelector?.('button[aria-label="More options"]') === btn) break;
                    card = card.parentElement;
                }
                if (!card) continue;
                const spin = card.querySelector(
                    '[role="progressbar"], [aria-busy="true"], [class*="spinner"], [class*="loading"], svg[class*="animate"]'
                );
                const canPlay = card.querySelector(
                    'button[aria-label*="Play"], button[aria-label="Publish clip"], button[aria-label="Remix clip"]'
                );
                if (spin || !canPlay) busy += 1;
            }
            return busy;
        }""",
            n,
        )
    except Exception:
        return n


def workspace_clip_info(page: Page) -> dict:
    panel = _right_workspace_panel(page)
    box = panel.bounding_box() or {}
    return {"mode": "more_options", "count": workspace_clip_count(page), "panel_width": box.get("width")}


def prepare_workspace(page: Page, *, wait_sec: int = 50) -> int:
    page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=30_000)
    try:
        page.wait_for_load_state("networkidle", timeout=12_000)
    except Exception:
        pass
    time.sleep(3)
    dismiss_restore_dialog(page)
    focus_my_workspace(page)
    scroll_workspace_top(page)

    deadline = time.time() + wait_sec
    while time.time() < deadline:
        n = workspace_clip_count(page)
        if n > 0:
            return n
        time.sleep(2)

    page.reload(wait_until="domcontentloaded", timeout=30_000)
    time.sleep(4)
    dismiss_restore_dialog(page)
    focus_my_workspace(page)
    scroll_workspace_top(page)
    return workspace_clip_count(page)


def _mouse_click_locator(page: Page, loc: Locator) -> bool:
    try:
        loc.scroll_into_view_if_needed(timeout=10_000)
        box = loc.bounding_box()
        if not box:
            return False
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        return True
    except Exception:
        return False


def click_more_options(page: Page, card_index: int) -> bool:
    """Real mouse click — required; .click() is blocked by card-popout-boundary.

    This now also clicks "Download" and confirms the format-picker modal
    opens, all in one call. It used to stop after confirming "Download" was
    visible, leaving the actual click to a separate later function
    (activate_download_submenu / hover_download_menu) that re-resolved the
    same locator and clicked it. Live testing kept failing at that second,
    separate lookup -- consistently, even after removing every explicit
    sleep between the two steps -- which points to this context menu having
    its own short auto-dismiss rather than a pure timing issue we could
    out-wait with longer timeouts. Acting on the same already-resolved
    locator immediately, with no intervening Python-level round trip back
    out to the caller, is the most robust way to beat that.
    """
    btn = _more_buttons(page).nth(card_index)
    if not _mouse_click_locator(page, btn):
        return False
    time.sleep(0.8)
    try:
        item = page.get_by_text("Download", exact=True).first
        item.wait_for(state="visible", timeout=5000)
        if not _mouse_click_locator(page, item):
            return False
        # Confirm the format-picker modal actually opened. The confirm
        # button reads "Unlock & Download" the first time a song is
        # downloaded, but a song already unlocked in an earlier run shows
        # a plain "Download" button instead -- same modal, different
        # label. Checking for the "WAV" format row is a more reliable
        # signal that survives both cases (it's part of the modal body,
        # not the action button whose text depends on unlock state).
        page.get_by_text("WAV", exact=True).first.wait_for(
            state="visible", timeout=6000
        )
        return True
    except Exception:
        return False


def activate_download_submenu(page: Page) -> bool:
    """Kept for compatibility with existing call sites: the real work now
    happens inside click_more_options() itself (see its docstring for why).
    By the time callers reach this, the format-picker modal is already open."""
    return True


def hover_download_menu(page: Page) -> bool:
    return activate_download_submenu(page)


def _format_row_selected(page: Page, name: str) -> bool:
    """The Download modal marks the active format row with a checkmark;
    verify the click actually changed selection before confirming."""
    try:
        return bool(
            page.evaluate(
                """(name) => {
                const rows = [...document.querySelectorAll('*')].filter(
                    e => e.children.length === 0 && (e.textContent || '').trim() === name
                );
                for (const r of rows) {
                    const row = r.closest('button, [role="button"], li, div[class*="row" i]') || r.parentElement;
                    if (row && row.offsetParent && row.querySelector('svg, [class*="check" i]')) return true;
                }
                return false;
            }""",
                name,
            )
        )
    except Exception:
        return False


def click_download_format(page: Page) -> bool:
    """New Download modal: click a format row (WAV lossless if the plan has
    it unlocked, else MP3), verify the checkmark actually moved, then
    confirm with the modal's action button.

    That button reads "Unlock & Download" the first time a given song is
    downloaded, but once a song has already been unlocked (e.g. a retry
    after an earlier run in the same session already unlocked it), Suno
    shows a plain "Download" button instead -- same modal and flow,
    different label. Try both texts instead of the exact-match-only
    "Unlock & Download" that used to make every retry on an
    already-unlocked song fail.
    """
    for name in ("WAV", "MP3", "WAV Audio", "MP3 Audio"):
        try:
            loc = page.get_by_text(name, exact=True).first
            if not loc.is_visible(timeout=2000):
                continue
            _mouse_click_locator(page, loc)
            time.sleep(0.6)
            if _format_row_selected(page, name):
                break
        except Exception:
            continue
    else:
        return False
    try:
        confirm = page.get_by_text("Unlock & Download", exact=True).first
        confirm.wait_for(state="visible", timeout=2000)
        return _mouse_click_locator(page, confirm)
    except Exception:
        pass
    try:
        # Plain "Download" also matches the modal's heading ("Download
        # '<title>'"), so target the button role specifically to avoid
        # clicking that instead of the actual confirm button.
        confirm = page.get_by_role("button", name="Download", exact=True).first
        confirm.wait_for(state="visible", timeout=3000)
        return _mouse_click_locator(page, confirm)
    except Exception:
        return False


def open_clip_context_menu(page: Page, card_index: int) -> bool:
    return click_more_options(page, card_index)


def ensure_list_view(page: Page) -> None:
    return


def find_card_index_for_title(page: Page, expected: str, *, scan: int = 40) -> int | None:
    from suno_title_match import best_title_match

    titles = workspace_top_titles(page, scan)
    return best_title_match(expected, titles)

