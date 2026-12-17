"""Locate the City Lights private test upload on Rumble's content dashboard and
delete it. Reuses the logged-in persistent profile.

Usage:
    python3 scripts/rumble_delete_city_lights.py            # discover only (screenshots)
    python3 scripts/rumble_delete_city_lights.py --delete   # actually delete
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.config_loader import load_config
from agents.rumble_uploader import _browser_context

CONTENT_URL = "https://rumble.com/account/content"
TITLE_NEEDLE = "city lights"
OUT = Path("/Volumes/SV_CACHE/stateverge_music_review/_rumble_debug")


def _shot(page, name: str) -> None:
    try:
        page.screenshot(path=str(OUT / name), full_page=True)
    except Exception:
        pass


def _find_row(page):
    """Return the content row element whose text contains the needle, else None."""
    return page.evaluate_handle(
        """(needle) => {
            const rows = [...document.querySelectorAll('*')].filter(e => {
                const t = (e.innerText||'').toLowerCase();
                return t.includes(needle) && e.querySelector && e.children.length;
            });
            // smallest element that still contains the title (the row container)
            rows.sort((a,b)=> (a.innerText||'').length - (b.innerText||'').length);
            return rows[0] || null;
        }""",
        TITLE_NEEDLE,
    )


def main() -> int:
    do_delete = "--delete" in sys.argv
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    with _browser_context(cfg, headless=True) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(CONTENT_URL, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(3000)

        # Try the dashboard search box first.
        search = None
        for sel in ("input[type=search]", "input[placeholder*='earch']", ".search input", "input[name*=search]"):
            search = page.query_selector(sel)
            if search:
                break
        if search:
            try:
                search.click()
                search.fill(TITLE_NEEDLE)
                page.keyboard.press("Enter")
                page.wait_for_timeout(4000)
            except Exception:
                pass

        txt = (page.evaluate("() => document.body.innerText || ''") or "").lower()
        if TITLE_NEEDLE not in txt:
            print("[not-found] City Lights not visible after search; dumping page text head")
            print(txt[:800])
            _shot(page, "content_search.png")
            return 2

        _shot(page, "content_found.png")
        print("[found] City Lights present on content page")

        EXACT = "city lights - original healing"
        VID = "v7bi0ce"  # City Lights video id (from /v7bi0ce-...html)
        page.on("dialog", lambda d: d.accept())  # accept any native confirm()

        # Isolate the City Lights row: the smallest ancestor of its v7bi0ce link that
        # also holds the row's .action-red (Delete) and .activate-dd (menu toggle),
        # AND contains no OTHER video link -> guarantees we never touch a neighbour row.
        scoped = page.evaluate(
            """([vid]) => {
                const link=document.querySelector('a[href*="'+vid+'"]');
                if(!link) return {ok:false, why:'no-link'};
                let host=link;
                for(let i=0;i<12 && host.parentElement;i++){
                    host=host.parentElement;
                    const del=host.querySelector('.action-red');
                    const tog=host.querySelector('.activate-dd');
                    if(del && tog){
                        const others=[...host.querySelectorAll('a[href$=".html"]')]
                            .filter(a=>!(a.getAttribute('href')||'').includes(vid));
                        if(others.length) return {ok:false, why:'too-broad', others:others.length};
                        host.setAttribute('data-cl-row','1');
                        return {ok:true,
                                delHref:del.getAttribute('href')||'', delText:(del.innerText||'').trim()};
                    }
                }
                return {ok:false, why:'no-controls'};
            }""",
            [VID],
        )
        print("[scope]", scoped)
        if not scoped or not scoped.get("ok"):
            print("[abort] cannot isolate City Lights row safely; not deleting.")
            return 3

        # Open the row's dropdown so its red Delete becomes actionable.
        tog = page.query_selector('[data-cl-row="1"] .activate-dd')
        if tog:
            try:
                tog.scroll_into_view_if_needed(); tog.click()
            except Exception:
                try: tog.click(force=True)
                except Exception: pass
            page.wait_for_timeout(1000)
        _shot(page, "content_menu.png")

        del_state = page.evaluate(
            """() => { const d=document.querySelector('[data-cl-row="1"] .action-red');
                if(!d) return 'missing'; const r=d.getBoundingClientRect();
                return (r.width>0&&r.height>0&&d.offsetParent!==null)?'visible':'hidden'; }"""
        )
        print("[row-delete-state]", del_state)

        if not do_delete:
            print("\nDiscovery only: City Lights row isolated. Re-run with --delete to remove it.")
            return 0

        clicked = page.evaluate(
            """() => { const d=document.querySelector('[data-cl-row="1"] .action-red');
                if(d){ d.click(); return d.getAttribute('href')||(d.innerText||'').trim(); } return ''; }"""
        )
        print("[delete-click]", clicked or "NONE")
        page.wait_for_timeout(1500)
        _shot(page, "content_confirm.png")

        # SAFETY: only confirm if the open dialog is actually about City Lights.
        dlg = page.evaluate(
            """() => {
                const cand=[...document.querySelectorAll('div,section,form')]
                    .find(e=>/are you sure you want to delete/i.test(e.innerText||'') && (e.innerText||'').length<400);
                return cand ? (cand.innerText||'').trim() : '';
            }"""
        )
        print("[dialog-text]", repr(dlg[:120]))
        if EXACT not in (dlg or "").lower():
            print("[abort] delete dialog is NOT about City Lights; cancelling without confirm.")
            return 6

        # Click the dialog's affirmative button (Confirm/Yes/OK) — never a 'Delete' menu item.
        confirmed = page.evaluate(
            """() => {
                const btns=[...document.querySelectorAll('button,a,[role=button]')]
                    .filter(b=>{const r=b.getBoundingClientRect();
                        return r.width>0 && r.height>0 && b.offsetParent!==null;});
                const c=btns.find(b=>/^(confirm|yes|ok|确认)$/i.test((b.innerText||'').trim()));
                if(c){ c.click(); return (c.innerText||'').trim(); }
                return '';
            }"""
        )
        print("[confirm-click]", confirmed or "NONE")
        page.wait_for_timeout(3500)
        _shot(page, "content_after_delete.png")

        # Verify by re-searching City Lights explicitly.
        page.goto(CONTENT_URL, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(2500)
        s2 = page.query_selector("input[type=search]") or page.query_selector(".search input")
        if s2:
            try:
                s2.click(); s2.fill("City Lights"); page.keyboard.press("Enter"); page.wait_for_timeout(3500)
            except Exception:
                pass
        still = page.evaluate("() => !!document.querySelector('a[href*=\"v7bi0ce\"]')")
        print("[result] city_lights_still_present =", still)
        return 0 if not still else 7
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
