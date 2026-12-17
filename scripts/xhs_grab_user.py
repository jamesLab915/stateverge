"""
xhs_grab_user.py — grab ALL notes (videos + images) from a Xiaohongshu creator.

It opens a creator profile (or a share short-link that points to one), scrolls
the feed to lazily load every note card, collects each note URL *with its
xsec_token*, then downloads each note by reusing scripts/xhs_grab.py.

Usage
-----
1) Make sure you have a fresh login session first (the saved one expires):

    ./.venv/bin/python scripts/xhs_grab.py --login

2) Grab the whole profile (short-link or full /user/profile/<id> URL both work):

    ./.venv/bin/python scripts/xhs_grab_user.py "https://xhslink.com/m/XXXX"

Useful flags:
    --max N          stop after collecting N note links (default: all)
    --videos-only    skip pure-image notes (only download notes that have video)
    --headful        show the browser window (debug / watch the scrolling)
    --collect-only   just print + save the note URL list, do not download
    --out DIR        output root (default: assets/xhs)

Output: one folder per note under assets/xhs/<note_id>/ (video_xx.mp4, imgs,
caption.txt, _meta.json), plus a urls list at assets/xhs/_profile_<uid>.txt.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import xhs_grab  # noqa: E402  (reuse its grab_note + state file + UA)

DEFAULT_STATE = xhs_grab.DEFAULT_STATE
DEFAULT_OUT = xhs_grab.DEFAULT_OUT
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)

LOG = "[xhs_grab_user]"


def log(msg: str) -> None:
    print(f"{LOG} {msg}", flush=True)


def _is_login_page(url: str) -> bool:
    return "/login" in urlparse(url).path


def cmd_login_poll(state_path: Path, timeout_sec: int = 240) -> int:
    """Open a real browser and auto-save the session once login is detected.

    No ENTER needed: we poll the cookies for `web_session` (set after a
    successful XHS login) and persist storage_state as soon as it appears.
    """
    sp = xhs_grab._load_playwright()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with sp() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context(
            user_agent=UA, viewport={"width": 1280, "height": 900}, locale="zh-CN",
        )
        page = ctx.new_page()
        page.goto("https://www.xiaohongshu.com/explore", wait_until="domcontentloaded")
        log("a browser window opened. Scan the QR / log in to Xiaohongshu...")
        deadline = time.time() + timeout_sec
        logged_in = False
        while time.time() < deadline:
            try:
                cookies = ctx.cookies()
            except Exception:  # noqa: BLE001
                cookies = []
            names = {c.get("name") for c in cookies}
            if "web_session" in names and any(c.get("name") == "web_session" and c.get("value")
                                              for c in cookies):
                logged_in = True
                break
            page.wait_for_timeout(2000)
        if logged_in:
            ctx.storage_state(path=str(state_path))
            log(f"login detected; saved session -> {state_path}")
            rc = 0
        else:
            log(f"timeout after {timeout_sec}s without login; nothing saved")
            rc = 1
        browser.close()
    return rc


# JS that reads the creator's note feed straight out of window.__INITIAL_STATE__.
# The profile note cards have empty hrefs (navigation is JS-driven), so the DOM
# is useless — but user.notes holds {noteCard:{noteId,xsecToken,type,...}}.
_NOTES_JS = r"""
() => {
  const st = window.__INITIAL_STATE__;
  const u = st && st.user;
  let notes = u && u.notes;
  let raw = notes && (notes._rawValue || notes._value || notes);
  const out = [];
  const tabs = Array.isArray(raw) ? raw : [];
  for (const tab of tabs) {
    if (!Array.isArray(tab)) continue;
    for (const it of tab) {
      if (!it || typeof it !== 'object') continue;
      const nc = it.noteCard || {};
      const id = nc.noteId || it.id || it.noteId;
      const tok = it.xsecToken || nc.xsecToken || '';
      if (id) out.push({ id: String(id), token: String(tok || ''),
                         type: String(nc.type || ''),
                         title: String(nc.displayTitle || '') });
    }
  }
  return out;
}
"""


def _build_note_url(note_id: str, token: str) -> str:
    base = f"https://www.xiaohongshu.com/explore/{note_id}"
    if token:
        from urllib.parse import quote
        return f"{base}?xsec_token={quote(token, safe='=')}&xsec_source=pc_user"
    return base


def collect_note_links(page, max_links: int = 0, idle_rounds: int = 6,
                       videos_only: bool = False) -> list[str]:
    """Scroll the profile feed and read note ids+tokens from __INITIAL_STATE__."""
    seen: dict[str, dict] = {}  # note_id -> {token,type,title}
    stale = 0
    last_count = 0
    round_no = 0

    while True:
        round_no += 1
        try:
            notes = page.evaluate(_NOTES_JS) or []
        except Exception as e:  # noqa: BLE001
            log(f"  WARN state read failed: {e}")
            notes = []
        for n in notes:
            nid = n.get("id")
            if not nid:
                continue
            if nid not in seen:
                seen[nid] = n
            elif n.get("token") and not seen[nid].get("token"):
                seen[nid] = n

        count = len(seen)
        if max_links and count >= max_links:
            log(f"  reached --max={max_links}; stopping scroll")
            break
        if count == last_count:
            stale += 1
        else:
            stale = 0
        log(f"  scroll {round_no}: {count} notes so far"
            + (f" (no new x{stale})" if stale else ""))
        if stale >= idle_rounds:
            log("  feed stopped growing; assuming all notes loaded")
            break
        last_count = count

        page.mouse.wheel(0, 4200)
        page.wait_for_timeout(1400)

    items = list(seen.values())
    if videos_only:
        before = len(items)
        items = [n for n in items if n.get("type") == "video"]
        log(f"  videos-only: kept {len(items)}/{before} notes")
    if max_links:
        items = items[:max_links]
    return [_build_note_url(n["id"], n.get("token", "")) for n in items]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Grab every note from an XHS creator profile.")
    ap.add_argument("profile_url", nargs="?", default=None,
                    help="profile URL or xhslink short-link pointing to a profile")
    ap.add_argument("--login", action="store_true",
                    help="open a browser and auto-save the session (no ENTER needed)")
    ap.add_argument("--state", type=Path, default=DEFAULT_STATE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--max", type=int, default=0, help="cap number of notes (0 = all)")
    ap.add_argument("--videos-only", action="store_true",
                    help="only download notes that contain a video")
    ap.add_argument("--headful", action="store_true")
    ap.add_argument("--collect-only", action="store_true",
                    help="only collect+save the note URL list, do not download")
    ap.add_argument("--pause-sec", type=float, default=2.0)
    ap.add_argument("--storyboard", action="store_true")
    ns = ap.parse_args(argv)

    if ns.login:
        return cmd_login_poll(ns.state)
    if not ns.profile_url:
        ap.error("profile_url is required (or use --login)")

    sp = xhs_grab._load_playwright()
    if not ns.state.is_file():
        log(f"ERROR no session at {ns.state}. Run first:")
        log(f"  ./.venv/bin/python scripts/xhs_grab.py --login")
        return 1
    ns.out.mkdir(parents=True, exist_ok=True)

    with sp() as p:
        browser = p.chromium.launch(headless=not ns.headful)
        context = browser.new_context(
            storage_state=str(ns.state), user_agent=UA,
            viewport={"width": 1280, "height": 900}, locale="zh-CN",
        )
        page = context.new_page()
        log(f"opening {ns.profile_url}")
        page.goto(ns.profile_url, wait_until="domcontentloaded", timeout=45000)
        try:
            page.wait_for_selector("section.note-item", timeout=20000)
        except Exception:  # noqa: BLE001
            log("  WARN no note-item cards within 20s (empty profile / login / layout change)")
        page.wait_for_timeout(2000)

        if _is_login_page(page.url):
            log("ERROR redirected to LOGIN — your session expired.")
            log("  Re-login then retry:")
            log("    ./.venv/bin/python scripts/xhs_grab.py --login")
            browser.close()
            return 2

        uid = urlparse(page.url).path.rstrip("/").split("/")[-1] or "unknown"
        log(f"profile resolved: user={uid}")
        log(f"  page title: {page.title()}")

        # The profile feed only exposes real note-ids once the lazy user_posted
        # API fires; intermittently XHS serves a stripped-id SSR shell instead.
        # Reload + retry a few times until ids appear.
        max_attempts = 5
        links: list[str] = []
        for attempt in range(1, max_attempts + 1):
            links = collect_note_links(page, max_links=ns.max, videos_only=ns.videos_only)
            if links:
                log(f"collected {len(links)} note links (attempt {attempt})")
                break
            log(f"  attempt {attempt}/{max_attempts}: 0 ids (stripped feed); "
                "reloading and retrying...")
            if attempt < max_attempts:
                page.wait_for_timeout(2500)
                try:
                    page.goto(ns.profile_url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(2500)
                except Exception:  # noqa: BLE001
                    pass

        if not links:
            n_cards = page.eval_on_selector_all("section.note-item", "e => e.length")
            if n_cards:
                log(f"NOTE: {n_cards} note cards are on the page, but Xiaohongshu has "
                    "stripped their note-ids from the profile feed (anti-scraping). "
                    "Profile-wide auto-grab is blocked here.")
                log("Reliable workaround: open each note and copy its share link, then run:")
                log("  ./.venv/bin/python scripts/xhs_grab.py --urls-file urls.txt")

        list_file = ns.out / f"_profile_{uid}.txt"
        list_file.write_text("\n".join(links) + "\n", encoding="utf-8")
        log(f"saved link list -> {list_file}")

        if ns.collect_only or not links:
            browser.close()
            return 0

        ok = fail = skipped = 0
        for i, url in enumerate(links, start=1):
            log(f"[{i}/{len(links)}] {url}")
            nid = xhs_grab.extract_note_id_from_url(url)
            if nid and (ns.out / nid / "_meta.json").is_file():
                skipped += 1
                log(f"  skip (already downloaded) note={nid}")
                continue
            try:
                r = xhs_grab.grab_note(url, context, ns.out)
            except Exception as e:  # noqa: BLE001
                r = {"ok": False, "error": str(e)}
            if r.get("ok"):
                if ns.videos_only and not r.get("videos"):
                    skipped += 1
                    log(f"  skip (no video) note={r.get('note_id')}")
                else:
                    ok += 1
                    log(f"  OK note={r.get('note_id')} videos={r.get('videos')} "
                        f"images={r.get('images')} -> {r.get('out_dir')}/")
            else:
                fail += 1
                log(f"  FAIL {r.get('error')}")
            if i < len(links) and ns.pause_sec > 0:
                time.sleep(ns.pause_sec)

        log(f"DONE total={len(links)} ok={ok} fail={fail} skipped={skipped}")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
