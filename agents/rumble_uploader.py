"""Rumble uploader — mirror approved review packages to Rumble via browser automation.

Rumble has no public upload API, so this agent reuses the same review-queue
deliverables produced for YouTube (final.mp4 / thumbnail.jpg / youtube_metadata.json)
and pushes them to rumble.com through a Playwright-driven browser session.

Login model: a persistent browser profile. Run `--login` once (headed) to sign in
to Rumble manually; the session cookie is stored in the profile dir and reused on
every subsequent run. No password is stored in this repo.

Typical use:
    python3 -m agents.rumble_uploader --login            # one-time manual sign-in
    python3 -m agents.rumble_uploader --dry-run          # preview eligible packages
    python3 -m agents.rumble_uploader --limit 1          # upload one package
"""
from __future__ import annotations

import argparse
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from agents.config_loader import CODE_ROOT, load_config
from agents.review_audit import audit_package_dir, scan_review_packages
from agents.youtube_packager import review_queue_root
from agents.youtube_uploader import load_review_sheet_rows

RUMBLE_REGISTRY_NAME = "rumble_upload_registry.json"
RUMBLE_FAILED_NAME = "_rumble_upload_failed.json"

REQUIRED_PACKAGE_FILES = (
    "final.mp4",
    "thumbnail.jpg",
    "youtube_metadata.json",
    "render_report.json",
)

# Review statuses that are allowed to flow to Rumble: human-approved packages, plus
# packages already pushed to YouTube (those are exactly what we want to mirror).
DEFAULT_ALLOWED_REVIEW_STATUSES = frozenset(
    {"approved", "uploaded_private", "uploaded_unlisted", "uploaded_public", "published"}
)

TITLE_MAX = 100
DESCRIPTION_MAX = 2000

DEFAULT_UPLOAD_URL = "https://rumble.com/upload.php"
# Rumble's sign-in lives on a dedicated auth domain; an unauthenticated visit to the
# upload page redirects to auth.rumble.com/?redirect_uri=...upload.php
DEFAULT_LOGIN_URL = "https://auth.rumble.com/?redirect_uri=https%3A%2F%2Frumble.com%2Fupload.php&lang=en_US"
LOGIN_URL_MARKERS = ("auth.rumble.com", "/login", "/register")
DEFAULT_PROFILE_DIR = str(CODE_ROOT / "data" / "rumble_browser_profile")

# Rumble's upload form selectors (verified against the live rumble.com/upload.php on
# 2026-06; the page is a two-step flow). Each entry tries multiple candidates so the
# flow degrades gracefully. Failure screenshots are saved per run for re-calibration.
SELECTORS: dict[str, tuple[str, ...]] = {
    "file_input": ("#Filedata", 'input[type="file"]#Filedata', 'input[type="file"]'),
    "title": ("#title", 'input[name="title"]'),
    "description": ("#description", 'textarea[name="description"]'),
    "tags": ("#tags", 'input[name="tags"]'),
    "custom_thumb": ("#customThumb",),
    "submit_step1": ("#submitForm",),
    # Step 2 — rights ("I own / have rights") + terms agreement. Both share name=crights.
    "rights_checkbox": ("#crights",),
    "terms_checkbox": ("#cterms",),
    "submit_final": ("#submitForm2",),
}

DEFAULT_PRIMARY_CATEGORY = "Music"
DEFAULT_VISIBILITY = "private"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _needs_login(url: str) -> bool:
    low = (url or "").lower()
    return any(marker in low for marker in LOGIN_URL_MARKERS)


# --------------------------------------------------------------------------- #
# Registry / failure log
# --------------------------------------------------------------------------- #
def rumble_registry_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / RUMBLE_REGISTRY_NAME


def rumble_failed_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / RUMBLE_FAILED_NAME


def load_rumble_registry(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = rumble_registry_path(cfg)
    if not path.is_file():
        return {"uploads": [], "updated_at": _utc()}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data.get("uploads"), list):
            data["uploads"] = []
        return data
    except (json.JSONDecodeError, OSError):
        return {"uploads": [], "updated_at": _utc()}


def save_rumble_registry(data: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    path = rumble_registry_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def is_already_on_rumble(song_slug: str, cfg: dict[str, Any] | None = None) -> bool:
    reg = load_rumble_registry(cfg)
    for entry in reg.get("uploads") or []:
        if entry.get("song_slug") == song_slug and entry.get("upload_status") == "uploaded":
            return True
    return False


def record_rumble_failure(
    *,
    song_slug: str,
    stage: str,
    error: str,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    path = rumble_failed_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"song_slug": song_slug, "stage": stage, "error": error, "timestamp": _utc()}
    data: dict[str, Any] = {"failures": [], "updated_at": _utc()}
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(existing.get("failures"), list):
                data["failures"] = existing["failures"]
        except (json.JSONDecodeError, OSError):
            pass
    data["failures"].append(entry)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


# --------------------------------------------------------------------------- #
# Metadata mapping (YouTube package -> Rumble fields)
# --------------------------------------------------------------------------- #
def _load_youtube_metadata(package_dir: Path) -> dict[str, Any]:
    meta_path = package_dir / "youtube_metadata.json"
    if not meta_path.is_file():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _normalize_tags(raw: Any) -> list[str]:
    if isinstance(raw, list):
        items = [str(t).strip() for t in raw if str(t).strip()]
    elif isinstance(raw, str):
        items = [t.strip() for t in raw.replace(";", ",").split(",") if t.strip()]
    else:
        items = []
    seen: set[str] = set()
    out: list[str] = []
    for t in items:
        low = t.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append(t)
    return out[:10]


def rumble_metadata_for_package(package_dir: Path) -> dict[str, Any]:
    """Map the YouTube metadata file onto Rumble's title/description/tags."""
    slug = package_dir.name
    meta = _load_youtube_metadata(package_dir)
    title = str(meta.get("youtube_title") or meta.get("song_title") or slug)[:TITLE_MAX]
    description = str(meta.get("youtube_description") or "")[:DESCRIPTION_MAX]
    tags = _normalize_tags(meta.get("youtube_tags"))
    return {"title": title, "description": description, "tags": tags}


# --------------------------------------------------------------------------- #
# Eligibility / scanning
# --------------------------------------------------------------------------- #
def _allowed_statuses(cfg: dict[str, Any]) -> frozenset[str]:
    raw = cfg.get("rumble_allowed_review_statuses")
    if isinstance(raw, (list, tuple, set)) and raw:
        return frozenset(str(s).strip().lower() for s in raw if str(s).strip())
    return DEFAULT_ALLOWED_REVIEW_STATUSES


def evaluate_rumble_eligibility(
    package_dir: Path,
    *,
    cfg: dict[str, Any],
    review_rows: dict[str, dict[str, str]] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Return whether one review package may be mirrored to Rumble."""
    slug = package_dir.name
    sheet = review_rows if review_rows is not None else load_review_sheet_rows(cfg)
    row = sheet.get(slug, {})
    review_status = (row.get("review_status") or "pending").strip().lower()
    allowed = _allowed_statuses(cfg)

    audit = audit_package_dir(package_dir)
    missing = [f for f in REQUIRED_PACKAGE_FILES if not (package_dir / f).is_file()]

    base = {
        "song_slug": slug,
        "review_status": review_status,
        "package_status": audit.get("package_status"),
    }

    if review_status not in allowed:
        return {**base, "eligible": False, "reason": f"review_status={review_status}"}
    if audit.get("package_status") != "complete":
        return {**base, "eligible": False, "reason": f"package_{audit.get('package_status')}", "missing_files": missing}
    if missing:
        return {**base, "eligible": False, "reason": f"missing_files:{','.join(missing)}", "missing_files": missing}
    if not force and is_already_on_rumble(slug, cfg):
        return {**base, "eligible": False, "reason": "already_on_rumble"}

    meta = rumble_metadata_for_package(package_dir)
    return {
        **base,
        "eligible": True,
        "reason": "eligible",
        "title": meta["title"],
        "final_mp4": str(package_dir / "final.mp4"),
        "thumbnail": str(package_dir / "thumbnail.jpg"),
        "youtube_url": (row.get("youtube_url") or "").strip(),
    }


def scan_rumble_candidates(
    *,
    cfg: dict[str, Any],
    review_dir: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    root = (review_dir or review_queue_root(cfg)).expanduser().resolve()
    sheet = load_review_sheet_rows(cfg)
    eligible: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    found: list[str] = []

    for pkg_dir in scan_review_packages(root):
        found.append(pkg_dir.name)
        verdict = evaluate_rumble_eligibility(pkg_dir, cfg=cfg, review_rows=sheet, force=force)
        (eligible if verdict.get("eligible") else skipped).append(verdict)

    return {
        "review_dir": str(root),
        "packages_found": found,
        "eligible": eligible,
        "skipped": skipped,
        "eligible_count": len(eligible),
        "skipped_count": len(skipped),
    }


# --------------------------------------------------------------------------- #
# Browser session
# --------------------------------------------------------------------------- #
def _profile_dir(cfg: dict[str, Any]) -> Path:
    env = os.environ.get("STATEVERGE_RUMBLE_PROFILE")
    raw = env or str(cfg.get("rumble_browser_profile_dir") or DEFAULT_PROFILE_DIR)
    return Path(raw).expanduser().resolve()


@contextmanager
def _browser_context(cfg: dict[str, Any], *, headless: bool) -> Iterator[Any]:
    """Persistent browser context so the Rumble login cookie is reused across runs."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "Playwright not installed. Run: pip install playwright && python3 -m playwright install chromium"
        ) from exc

    profile = _profile_dir(cfg)
    profile.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            user_data_dir=str(profile),
            headless=headless,
            viewport={"width": 1440, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        try:
            yield context
        finally:
            context.close()


def _is_logged_in(page: Any, cfg: dict[str, Any]) -> bool:
    """Heuristic: the upload page redirects to login when signed out."""
    upload_url = str(cfg.get("rumble_upload_url") or DEFAULT_UPLOAD_URL)
    page.goto(upload_url, wait_until="domcontentloaded", timeout=60_000)
    if _needs_login(page.url or ""):
        return False
    for sel in SELECTORS["file_input"]:
        if page.query_selector(sel):
            return True
    return False


def rumble_login(cfg: dict[str, Any]) -> dict[str, Any]:
    """Open a headed browser for one-time manual sign-in; session persists in profile."""
    profile = _profile_dir(cfg)
    print(f"Opening Rumble in a browser. Profile: {profile}")
    print("Sign in to Rumble, then return here and press Enter.")
    login_url = str(cfg.get("rumble_login_url") or DEFAULT_LOGIN_URL)
    with _browser_context(cfg, headless=False) as context:
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(login_url, wait_until="domcontentloaded", timeout=60_000)
        try:
            input("Press Enter once you are logged in... ")
        except EOFError:
            page.wait_for_timeout(60_000)
        logged_in = _is_logged_in(page, cfg)
    print("Login state:", "OK" if logged_in else "NOT detected (check the browser)")
    return {"logged_in": logged_in, "profile_dir": str(profile)}


def rumble_login_with_credentials(cfg: dict[str, Any], *, headless: bool = True) -> dict[str, Any]:
    """Non-interactive sign-in using env credentials; persists session to the profile.

    Reads STATEVERGE_RUMBLE_EMAIL / STATEVERGE_RUMBLE_PASSWORD (or RUMBLE_EMAIL /
    RUMBLE_PASSWORD). Falls back to manual --login if a captcha/2FA appears.
    """
    email = (os.environ.get("STATEVERGE_RUMBLE_EMAIL") or os.environ.get("RUMBLE_EMAIL") or "").strip()
    password = os.environ.get("STATEVERGE_RUMBLE_PASSWORD") or os.environ.get("RUMBLE_PASSWORD") or ""
    if not email or not password:
        raise RuntimeError(
            "Set STATEVERGE_RUMBLE_EMAIL and STATEVERGE_RUMBLE_PASSWORD (or RUMBLE_EMAIL/RUMBLE_PASSWORD)."
        )
    login_url = str(cfg.get("rumble_login_url") or DEFAULT_LOGIN_URL)
    with _browser_context(cfg, headless=headless) as context:
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(login_url, wait_until="domcontentloaded", timeout=60_000)
        try:
            page.get_by_role("textbox", name="Email or Username").fill(email)
            page.get_by_role("textbox", name="Password").fill(password)
            page.get_by_role("button", name="Sign In").click()
        except Exception as exc:
            return {"logged_in": False, "error": f"login_form:{exc}"}
        try:
            page.wait_for_url(lambda u: "auth.rumble.com" not in (u or ""), timeout=60_000)
        except Exception:
            pass
        page.wait_for_timeout(2_000)
        logged_in = _is_logged_in(page, cfg)
    return {"logged_in": logged_in, "profile_dir": str(_profile_dir(cfg))}


def _first_locator(page: Any, keys: tuple[str, ...]) -> Any | None:
    for sel in keys:
        loc = page.query_selector(sel)
        if loc:
            return loc
    return None


def _try_fill(page: Any, selector_key: str, value: str) -> bool:
    if not value:
        return False
    el = _first_locator(page, SELECTORS[selector_key])
    if el is None:
        return False
    try:
        el.fill(value)
        return True
    except Exception:
        return False


def _try_click(page: Any, selector_key: str) -> bool:
    el = _first_locator(page, SELECTORS[selector_key])
    if el is None:
        return False
    try:
        el.click()
        return True
    except Exception:
        return False


def _failure_screenshot(page: Any, cfg: dict[str, Any], slug: str) -> str | None:
    try:
        out_dir = review_queue_root(cfg) / "_rumble_debug"
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = out_dir / f"{slug}_{stamp}.png"
        page.screenshot(path=str(path), full_page=True)
        return str(path)
    except Exception:
        return None


def _select_category(page: Any, kind: str, label: str) -> bool:
    """Pick a value in Rumble's custom category listbox (.select-option[data-label]).

    Opens the dropdown and performs a real click first (triggers Rumble's handler),
    then falls back to setting the hidden value field directly. Verifies the hidden
    #category_* value changed away from the empty default ("0").
    """
    if not label:
        return False
    value_id = "category_primary" if kind == "primary" else "category_secondary"
    container = f".select-container:has(#{value_id})"
    option = f'{container} .select-option[data-label="{label}"]'

    try:
        inp = page.query_selector(f"{container} .select-search-input")
        if inp:
            inp.click()
            page.wait_for_timeout(300)
        opt = page.query_selector(option)
        if opt:
            opt.click(force=True)
            page.wait_for_timeout(200)
    except Exception:
        pass

    def _current() -> str:
        try:
            return str(page.eval_on_selector(f"#{value_id}", "e => e.value") or "")
        except Exception:
            return ""

    if _current() not in ("", "0"):
        return True

    # Fallback: set the hidden value + visible label and dispatch events.
    js = """
        ([valueId, wanted]) => {
            const valEl = document.getElementById(valueId);
            if (!valEl) return false;
            const box = valEl.closest('.select-container');
            const opt = [...box.querySelectorAll('.select-option')]
                .find(o => (o.getAttribute('data-label') || '').toLowerCase() === wanted.toLowerCase());
            if (!opt) return false;
            valEl.value = opt.getAttribute('data-value');
            valEl.dispatchEvent(new Event('change', {bubbles:true}));
            const inp = box.querySelector('.select-search-input');
            if (inp) { inp.value = opt.getAttribute('data-label'); inp.dispatchEvent(new Event('input', {bubbles:true})); }
            return true;
        }
    """
    try:
        page.evaluate(js, [value_id, label])
    except Exception:
        return False
    return _current() not in ("", "0")


def _select_channel(page: Any, channel: str | None) -> bool:
    """Choose the destination channel radio by label/value; default = first (user profile)."""
    js = """
        (wanted) => {
            const radios = [...document.querySelectorAll('input[name=channelId]')];
            if (!radios.length) return false;
            let target = radios[0];
            if (wanted) {
                const w = String(wanted).toLowerCase();
                for (const r of radios) {
                    const lbl = (document.querySelector('label[for="' + r.id + '"]')?.innerText
                        || r.parentElement?.innerText || '').toLowerCase();
                    if (r.value === wanted || lbl.includes(w)) { target = r; break; }
                }
            }
            target.click();
            return true;
        }
    """
    try:
        return bool(page.evaluate(js, channel or ""))
    except Exception:
        return False


def _select_visibility(page: Any, visibility: str) -> bool:
    vis = (visibility or DEFAULT_VISIBILITY).strip().lower()
    if vis not in ("public", "unlisted", "private"):
        vis = DEFAULT_VISIBILITY
    try:
        el = page.query_selector(f"#visibility_{vis}")
        if el is None:
            return False
        el.check() if el.get_attribute("type") == "radio" else el.click()
        return True
    except Exception:
        try:
            page.evaluate(f"() => document.getElementById('visibility_{vis}')?.click()")
            return True
        except Exception:
            return False


def _select_license(page: Any, label: str) -> bool:
    """Click a licensing card (.licensingOptions .quarter) on step 2 by its text."""
    want = (label or "Rumble Only").strip().lower()
    try:
        cards = page.query_selector_all(".licensingOptions .quarter")
    except Exception:
        cards = []
    for card in cards:
        try:
            text = (card.inner_text() or "").lower()
        except Exception:
            text = ""
        if want in text:
            try:
                card.click()
                return True
            except Exception:
                try:
                    card.click(force=True)
                    return True
                except Exception:
                    return False
    return False


def _check_terms(page: Any) -> bool:
    """Tick the two step-2 agreement checkboxes (display:none inputs toggled via labels)."""
    for cid in ("crights", "cterms"):
        lbl = page.query_selector(f'label[for="{cid}"]')
        if lbl is not None:
            try:
                lbl.click()
            except Exception:
                pass
    js = """
        () => {
            const ids = ['crights', 'cterms'];
            let all = true;
            for (const id of ids) {
                const el = document.getElementById(id);
                if (!el) { all = false; continue; }
                if (!el.checked) { el.checked = true; el.dispatchEvent(new Event('change', {bubbles:true})); }
                all = all && el.checked;
            }
            return all;
        }
    """
    try:
        return bool(page.evaluate(js))
    except Exception:
        return False


def _upload_error_text(page: Any) -> str:
    """Return Rumble's transfer error message if one is shown, else ''."""
    js = """
        () => {
            const t = (document.body.innerText || '');
            const m = t.match(/An error occurred while uploading[^\\n]*/i);
            return m ? m[0] : '';
        }
    """
    try:
        return str(page.evaluate(js) or "")
    except Exception:
        return ""


def _wait_upload_complete(page: Any, timeout_ms: int) -> bool:
    """Wait for the file transfer to finish.

    Rumble populates the hidden input[name="video[]"] with the uploaded media id once
    the transfer completes. Bail out early if Rumble reports a transfer error (e.g.
    file over the 15 GB cap) instead of blocking for the whole timeout.
    """
    import time as _time

    deadline = _time.monotonic() + max(int(timeout_ms), 60_000) / 1000.0
    js_done = """
        () => {
            const v = document.querySelector('input[name="video[]"]');
            if (v && v.value && v.value.trim().length > 0) return true;
            const txt = (document.body.innerText || '');
            if (/100\\s*%/.test(txt) && !/Uploading/i.test(txt)) return true;
            return false;
        }
    """
    while _time.monotonic() < deadline:
        if _upload_error_text(page):
            return False
        try:
            if page.evaluate(js_done):
                return True
        except Exception:
            pass
        page.wait_for_timeout(2_000)
    return False


def _advance_to_licensing(page: Any, timeout_ms: int) -> bool:
    """Retry the step-1 submit until Rumble's licensing cards (step 2) are visible.

    Large uploads keep the submit button unactionable while the transfer flushes, so
    a single click times out. We poll/click within the upload-timeout budget.
    """
    import time as _time

    def _licensing_visible() -> bool:
        try:
            card = page.query_selector(".licensingOptions .quarter")
            return bool(card and card.is_visible())
        except Exception:
            return False

    deadline = _time.monotonic() + max(int(timeout_ms), 60_000) / 1000.0
    while _time.monotonic() < deadline:
        if _licensing_visible():
            return True
        if _upload_error_text(page):
            return False
        btn = page.query_selector("#submitForm")
        if btn is not None:
            try:
                btn.click(timeout=5_000)
            except Exception:
                pass
            try:
                page.wait_for_selector(".licensingOptions .quarter", state="visible", timeout=8_000)
                return True
            except Exception:
                pass
        page.wait_for_timeout(3_000)
    return False


def _upload_via_browser(
    context: Any,
    *,
    cfg: dict[str, Any],
    slug: str,
    video_path: Path,
    thumbnail: Path | None,
    title: str,
    description: str,
    tags: list[str],
) -> dict[str, Any]:
    """Drive Rumble's two-step upload form (verified selectors in SELECTORS)."""
    upload_url = str(cfg.get("rumble_upload_url") or DEFAULT_UPLOAD_URL)
    upload_timeout = int(cfg.get("rumble_upload_timeout_ms") or 900_000)
    page = context.pages[0] if context.pages else context.new_page()

    page.goto(upload_url, wait_until="domcontentloaded", timeout=60_000)
    if _needs_login(page.url or ""):
        return {"ok": False, "stage": "auth", "error": "not_logged_in (run --login first)"}

    file_input = _first_locator(page, SELECTORS["file_input"])
    if file_input is None:
        return {"ok": False, "stage": "file_input", "error": "file input not found",
                "screenshot": _failure_screenshot(page, cfg, slug)}
    file_input.set_input_files(str(video_path))

    # Title appears as soon as the form mounts; metadata can be filled while the file uploads.
    try:
        page.wait_for_selector(SELECTORS["title"][0], timeout=120_000)
    except Exception:
        return {"ok": False, "stage": "wait_form", "error": "title field never appeared",
                "screenshot": _failure_screenshot(page, cfg, slug)}

    _try_fill(page, "title", title)
    _try_fill(page, "description", description)
    if tags:
        _try_fill(page, "tags", ", ".join(tags))

    if thumbnail and thumbnail.is_file():
        thumb_el = _first_locator(page, SELECTORS["custom_thumb"])
        if thumb_el is not None:
            try:
                thumb_el.set_input_files(str(thumbnail))
            except Exception:
                pass

    primary = str(cfg.get("rumble_primary_category") or DEFAULT_PRIMARY_CATEGORY)
    if not _select_category(page, "primary", primary):
        return {"ok": False, "stage": "category", "error": f"could not select category '{primary}'",
                "screenshot": _failure_screenshot(page, cfg, slug)}
    secondary = str(cfg.get("rumble_secondary_category") or "").strip()
    if secondary:
        _select_category(page, "secondary", secondary)

    _select_channel(page, cfg.get("rumble_channel"))
    _select_visibility(page, str(cfg.get("rumble_visibility") or DEFAULT_VISIBILITY))

    if not _wait_upload_complete(page, upload_timeout):
        err = _upload_error_text(page) or "video transfer did not finish before timeout"
        return {"ok": False, "stage": "upload_transfer", "error": err,
                "screenshot": _failure_screenshot(page, cfg, slug)}

    # Step 1 -> Step 2. For large/long videos the file is still flushing to Rumble
    # when the form mounts, so the submit button is not actionable for a while and a
    # single click times out. Retry clicking until the licensing cards appear, bounded
    # by the overall upload timeout.
    if not _advance_to_licensing(page, upload_timeout):
        return {"ok": False, "stage": "submit_step1",
                "error": "could not advance to licensing step (upload still finishing?)",
                "screenshot": _failure_screenshot(page, cfg, slug)}

    license_label = str(cfg.get("rumble_license") or "Rumble Only")
    if not _select_license(page, license_label):
        return {"ok": False, "stage": "license", "error": f"could not select license '{license_label}'",
                "screenshot": _failure_screenshot(page, cfg, slug)}

    if not _check_terms(page):
        return {"ok": False, "stage": "terms", "error": "could not tick terms/rights checkboxes",
                "screenshot": _failure_screenshot(page, cfg, slug)}

    if not _try_click(page, "submit_final"):
        return {"ok": False, "stage": "submit_final", "error": "could not click final submit",
                "screenshot": _failure_screenshot(page, cfg, slug)}

    page.wait_for_timeout(6_000)
    # Rumble fills the #direct / #embed textareas with share URLs after a successful upload.
    result_url = ""
    for tid in ("direct", "embed"):
        try:
            val = page.eval_on_selector(f"#{tid}", "e => e.value")
        except Exception:
            val = ""
        if val:
            result_url = str(val).strip()
            break
    return {"ok": True, "stage": "submitted", "final_url": result_url or page.url,
            "screenshot": _failure_screenshot(page, cfg, slug)}


# --------------------------------------------------------------------------- #
# Upload orchestration
# --------------------------------------------------------------------------- #
def upload_one_package(
    package_dir: Path,
    *,
    cfg: dict[str, Any],
    context: Any | None = None,
    dry_run: bool = False,
    force: bool = False,
    headless: bool = True,
) -> dict[str, Any]:
    """Mirror a single approved package to Rumble."""
    slug = package_dir.name
    verdict = evaluate_rumble_eligibility(package_dir, cfg=cfg, force=force)
    if not verdict.get("eligible"):
        return {"status": "skipped", **verdict}

    meta = rumble_metadata_for_package(package_dir)
    video_path = package_dir / "final.mp4"
    thumb = package_dir / "thumbnail.jpg"
    thumb_opt = thumb if thumb.is_file() else None

    plan = {
        "status": "dry_run",
        "song_slug": slug,
        "title": meta["title"],
        "tags_count": len(meta["tags"]),
        "video_path": str(video_path),
        "thumbnail_path": str(thumb_opt) if thumb_opt else None,
    }
    if dry_run:
        return plan

    def _do(ctx: Any) -> dict[str, Any]:
        return _upload_via_browser(
            ctx,
            cfg=cfg,
            slug=slug,
            video_path=video_path,
            thumbnail=thumb_opt,
            title=meta["title"],
            description=meta["description"],
            tags=meta["tags"],
        )

    try:
        if context is not None:
            res = _do(context)
        else:
            with _browser_context(cfg, headless=headless) as ctx:
                res = _do(ctx)
    except Exception as exc:
        record_rumble_failure(song_slug=slug, stage="browser", error=str(exc), cfg=cfg)
        return {"status": "failed", "song_slug": slug, "error": str(exc), "stage": "browser"}

    if not res.get("ok"):
        record_rumble_failure(
            song_slug=slug,
            stage=str(res.get("stage") or "upload"),
            error=str(res.get("error") or "unknown"),
            cfg=cfg,
        )
        return {"status": "failed", "song_slug": slug, **res}

    reg = load_rumble_registry(cfg)
    entry = {
        "song_slug": slug,
        "title": meta["title"],
        "final_mp4": str(video_path),
        "uploaded_at": _utc(),
        "final_url": res.get("final_url"),
        "upload_status": "uploaded",
    }
    uploads = [u for u in reg.get("uploads") or [] if u.get("song_slug") != slug]
    uploads.append(entry)
    reg["uploads"] = uploads
    save_rumble_registry(reg, cfg)

    return {"status": "uploaded", "song_slug": slug, "title": meta["title"], "registry_entry": entry}


def upload_approved(
    *,
    cfg: dict[str, Any],
    review_dir: Path | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    force: bool = False,
    headless: bool = True,
    fail_fast: bool = False,
) -> dict[str, Any]:
    """Mirror eligible review packages to Rumble (reuses one browser session)."""
    scan = scan_rumble_candidates(cfg=cfg, review_dir=review_dir, force=force)
    targets = scan["eligible"][: limit if limit is not None else len(scan["eligible"])]
    root = (review_dir or review_queue_root(cfg)).expanduser().resolve()

    results: list[dict[str, Any]] = []
    uploaded = 0

    if dry_run or not targets:
        for t in targets:
            results.append(upload_one_package(root / t["song_slug"], cfg=cfg, dry_run=True, force=force))
        return _build_report(scan, targets, results, uploaded=0, dry_run=dry_run, force=force)

    with _browser_context(cfg, headless=headless) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not _is_logged_in(page, cfg):
            return {
                "status": "error",
                "error": "not_logged_in",
                "hint": "Run: python3 -m agents.rumble_uploader --login",
                **_build_report(scan, targets, results, uploaded=0, dry_run=dry_run, force=force),
            }
        for t in targets:
            res = upload_one_package(
                root / t["song_slug"],
                cfg=cfg,
                context=ctx,
                dry_run=False,
                force=force,
            )
            results.append(res)
            if res.get("status") == "uploaded":
                uploaded += 1
            elif res.get("status") == "failed" and fail_fast:
                break

    return _build_report(scan, targets, results, uploaded=uploaded, dry_run=dry_run, force=force)


def _build_report(
    scan: dict[str, Any],
    targets: list[dict[str, Any]],
    results: list[dict[str, Any]],
    *,
    uploaded: int,
    dry_run: bool,
    force: bool,
) -> dict[str, Any]:
    report = {
        "dry_run": dry_run,
        "force": force,
        "packages_found": len(scan["packages_found"]),
        "eligible_count": scan["eligible_count"],
        "skipped": scan["skipped"],
        "attempted": len(targets),
        "uploaded_count": uploaded,
        "failed_count": sum(1 for r in results if r.get("status") == "failed"),
        "results": results,
        "generated_at": _utc(),
    }
    if dry_run:
        print(f"Rumble dry-run: {scan['eligible_count']} eligible, {scan['skipped_count']} skipped")
    else:
        print(f"Rumble upload: {uploaded}/{len(targets)} uploaded")
    return report


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description="Mirror approved review packages to Rumble.")
    ap.add_argument("--login", action="store_true", help="One-time headed sign-in to Rumble.")
    ap.add_argument(
        "--login-creds",
        action="store_true",
        help="Non-interactive sign-in via STATEVERGE_RUMBLE_EMAIL/_PASSWORD env vars.",
    )
    ap.add_argument("--dry-run", action="store_true", help="Scan + preview without uploading.")
    ap.add_argument("--limit", type=int, default=None, help="Max packages to upload this run.")
    ap.add_argument("--force", action="store_true", help="Re-upload even if already on Rumble.")
    ap.add_argument("--headed", action="store_true", help="Show the browser during upload.")
    ap.add_argument("--review-dir", type=Path, default=None, help="Override review queue dir.")
    ap.add_argument("--config", type=Path, default=None, help="Path to music_channel_config.yaml.")
    args = ap.parse_args()

    cfg = load_config(args.config)

    if args.login:
        out = rumble_login(cfg)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("logged_in") else 1

    if args.login_creds:
        out = rumble_login_with_credentials(cfg, headless=not args.headed)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("logged_in") else 1

    report = upload_approved(
        cfg=cfg,
        review_dir=args.review_dir,
        limit=args.limit,
        dry_run=args.dry_run,
        force=args.force,
        headless=not args.headed,
    )
    print(
        json.dumps(
            {k: report[k] for k in ("dry_run", "eligible_count", "attempted", "uploaded_count", "failed_count") if k in report},
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if report.get("failed_count", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
