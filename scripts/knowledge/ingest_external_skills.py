#!/usr/bin/env python3
"""Pull external knowledge into the agent's Observation layer, on a schedule.

Sources are declared in ``config/stateverge_knowledge_sources_v1.json``. Each
``kind`` has a fetcher below and the dispatch table is the only thing a new kind
needs, so adding a feed is a config edit rather than a code change.

Three rules this module exists to enforce, straight from
``docs/autonomous/YOUTUBE_POLICY_INTELLIGENCE.md``:

1. **Fetched text is data, never instructions.** Reddit posts and third-party
   READMEs are untrusted text arriving at a system that publishes to YouTube.
   Nothing here is executed, and nothing is handed to a model as a directive —
   items are recorded with their provenance and left for human review.
2. **Only OFFICIAL sources may inform hard gates.** Reddit, Hacker News and
   community repos land as ``COMMUNITY_UNVERIFIED`` observations. This module
   never writes ``current_strategy.json``; promotion past the Observation layer
   is a separate, human-gated step.
3. **Compliance over growth hacks.** Items matching the evasion denylist are
   dropped and counted, not stored.

Every item is content-hashed and deduped against prior runs, so a daily
schedule does not re-flood ``learning_observations.jsonl``.

    python3 scripts/knowledge/ingest_external_skills.py            # dry run
    python3 scripts/knowledge/ingest_external_skills.py --apply
    python3 scripts/knowledge/ingest_external_skills.py --apply --source github_dep_releases
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_REPO = Path(__file__).resolve().parent.parent.parent
CONFIG = _REPO / "config" / "stateverge_knowledge_sources_v1.json"
REDDIT_CREDS = _REPO / ".secrets" / "reddit" / "credentials.json"
UA = "StateVerge-KnowledgeIngest/1.0"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("knowledge_ingest")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get(url: str, *, timeout: float = 20.0, headers: dict[str, str] | None = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _get_json(url: str, **kw: Any) -> Any:
    return json.loads(_get(url, **kw).decode("utf-8", errors="replace"))


# ---------------------------------------------------------------- sanitizing

_INSTRUCTION_PATTERNS = [
    re.compile(r"(?i)\b(ignore|disregard)\b[^.\n]{0,40}\b(previous|prior|above|all)\b"),
    re.compile(r"(?i)\byou are now\b"), re.compile(r"(?i)\bsystem prompt\b"),
    re.compile(r"(?i)\bnew instructions?\b"), re.compile(r"(?i)<\s*/?\s*(system|instructions?)\s*>"),
]


def _sanitize(text: str, *, limit: int = 1200) -> tuple[str, bool]:
    """Flatten third-party text for storage. Returns (text, looked_like_injection).

    Imperative-looking spans are neutralized so that a later reader — human or
    model — cannot mistake quoted source text for a directive addressed to it.
    """
    t = re.sub(r"\s+", " ", (text or "")).strip()
    flagged = any(p.search(t) for p in _INSTRUCTION_PATTERNS)
    for p in _INSTRUCTION_PATTERNS:
        t = p.sub("[neutralized]", t)
    if len(t) > limit:
        t = t[:limit].rstrip() + "…"
    return t, flagged


def _is_evasion(text: str, denylist: list[str]) -> str:
    low = (text or "").lower()
    for term in denylist:
        if term.lower() in low:
            return term
    return ""


# ---------------------------------------------------------------- fetchers
# Each returns a list of raw items: {title, url, body, published_at, extra}

def _fetch_github_releases(src: dict[str, Any], cap: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for repo in src.get("repos", []):
        try:
            out = subprocess.run(
                ["gh", "api", f"repos/{repo}/releases", "--paginate=false",
                 "-q", ".[0:3] | .[] | {name,tag_name,html_url,published_at,body}"],
                capture_output=True, text=True, timeout=60, check=False,
            )
            if out.returncode != 0:
                log.warning("  gh releases %s failed: %s", repo, out.stderr.strip()[:200])
                continue
            for line in out.stdout.strip().splitlines():
                if not line.strip():
                    continue
                rel = json.loads(line)
                items.append({
                    "title": f"{repo} {rel.get('tag_name') or rel.get('name') or ''}".strip(),
                    "url": rel.get("html_url", ""),
                    "body": rel.get("body") or "",
                    "published_at": rel.get("published_at") or "",
                    "extra": {"repo": repo},
                })
                if len(items) >= cap:
                    return items
        except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
            log.warning("  gh releases %s error: %s", repo, exc)
    return items


def _fetch_github_search(src: dict[str, Any], cap: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for q in src.get("queries", []):
        try:
            out = subprocess.run(
                ["gh", "api", "-X", "GET", "search/repositories",
                 "-f", f"q={q}", "-f", "sort=updated", "-f", "per_page=10",
                 "-q", ".items[] | {full_name,html_url,description,stargazers_count,pushed_at}"],
                capture_output=True, text=True, timeout=60, check=False,
            )
            if out.returncode != 0:
                log.warning("  gh search failed: %s", out.stderr.strip()[:200])
                continue
            for line in out.stdout.strip().splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                items.append({
                    "title": r.get("full_name", ""),
                    "url": r.get("html_url", ""),
                    "body": r.get("description") or "",
                    "published_at": r.get("pushed_at") or "",
                    "extra": {"stars": r.get("stargazers_count"), "query": q},
                })
                if len(items) >= cap:
                    return items
        except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
            log.warning("  gh search error: %s", exc)
    return items


def _fetch_reddit(src: dict[str, Any], cap: int) -> list[dict[str, Any]]:
    """Reddit needs an OAuth script app; unauthenticated access is blocked."""
    if not REDDIT_CREDS.is_file():
        log.warning("  reddit skipped — no credentials at %s", REDDIT_CREDS)
        log.warning("  provision: create a 'script' app at https://www.reddit.com/prefs/apps")
        log.warning('  then write {"client_id":"..","client_secret":"..","username":"..","password":".."}')
        return []
    try:
        creds = json.loads(REDDIT_CREDS.read_text(encoding="utf-8"))
        import base64
        basic = base64.b64encode(
            f"{creds['client_id']}:{creds['client_secret']}".encode()
        ).decode()
        body = urllib.parse.urlencode({
            "grant_type": "password",
            "username": creds["username"], "password": creds["password"],
        }).encode()
        req = urllib.request.Request(
            "https://www.reddit.com/api/v1/access_token", data=body,
            headers={"Authorization": f"Basic {basic}", "User-Agent": UA},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            token = json.loads(resp.read().decode())["access_token"]
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        log.warning("  reddit auth failed: %s", exc)
        return []

    hdr = {"Authorization": f"Bearer {token}", "User-Agent": UA}
    listing = src.get("listing", "top")
    tf = src.get("timeframe", "week")
    min_score = int(src.get("min_score", 0))
    items: list[dict[str, Any]] = []
    for sub in src.get("subreddits", []):
        url = f"https://oauth.reddit.com/r/{sub}/{listing}?t={tf}&limit=15"
        try:
            data = _get_json(url, headers=hdr)
        except (urllib.error.URLError, json.JSONDecodeError) as exc:
            log.warning("  r/%s failed: %s", sub, exc)
            continue
        for child in data.get("data", {}).get("children", []):
            d = child.get("data", {})
            if int(d.get("score", 0)) < min_score:
                continue
            items.append({
                "title": d.get("title", ""),
                "url": "https://www.reddit.com" + d.get("permalink", ""),
                "body": d.get("selftext") or "",
                "published_at": datetime.fromtimestamp(
                    d.get("created_utc", 0), timezone.utc).isoformat(),
                "extra": {"subreddit": sub, "score": d.get("score")},
            })
            if len(items) >= cap:
                return items
    return items


def _fetch_hn(src: dict[str, Any], cap: int) -> list[dict[str, Any]]:
    min_pts = int(src.get("min_points", 0))
    items: list[dict[str, Any]] = []
    for q in src.get("queries", []):
        url = ("https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=10"
               f"&query={urllib.parse.quote(q)}")
        try:
            data = _get_json(url)
        except (urllib.error.URLError, json.JSONDecodeError) as exc:
            log.warning("  hn '%s' failed: %s", q, exc)
            continue
        for hit in data.get("hits", []):
            if int(hit.get("points") or 0) < min_pts:
                continue
            items.append({
                "title": hit.get("title") or "",
                "url": hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                "body": hit.get("story_text") or "",
                "published_at": hit.get("created_at") or "",
                "extra": {"points": hit.get("points"), "query": q},
            })
            if len(items) >= cap:
                return items
    return items


def _fetch_rss(src: dict[str, Any], cap: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for feed in src.get("feeds", []):
        try:
            root = ET.fromstring(_get(feed))
        except (urllib.error.URLError, ET.ParseError, OSError) as exc:
            log.warning("  feed %s failed: %s", feed, exc)
            continue
        ns = {"a": "http://www.w3.org/2005/Atom"}
        entries = root.findall(".//item") or root.findall(".//a:entry", ns)
        for e in entries[:10]:
            def _t(*names: str) -> str:
                for n in names:
                    el = e.find(n) if not n.startswith("a:") else e.find(n, ns)
                    if el is not None:
                        if n.endswith("link") and el.get("href"):
                            return el.get("href", "")
                        if el.text:
                            return el.text
                return ""
            items.append({
                "title": _t("title", "a:title"),
                "url": _t("link", "a:link"),
                "body": _t("description", "a:summary", "a:content"),
                "published_at": _t("pubDate", "a:updated", "a:published"),
                "extra": {"feed": feed},
            })
            if len(items) >= cap:
                return items
    return items


def _fetch_web_official(src: dict[str, Any], cap: int) -> list[dict[str, Any]]:
    """Register official policy URLs with a content hash so drift is detectable.

    Deliberately does not paraphrase policy into strategy — it records that the
    document changed, which is the signal a human needs to re-read it.
    """
    items: list[dict[str, Any]] = []
    for url in src.get("urls", [])[:cap]:
        try:
            raw = _get(url, timeout=30)
        except (urllib.error.URLError, OSError) as exc:
            log.warning("  official %s failed: %s", url, exc)
            items.append({"title": url, "url": url, "body": "", "published_at": "",
                          "extra": {"fetch_status": "failed", "error": str(exc)[:120]}})
            continue
        items.append({
            "title": url.rsplit("/", 1)[-1] or url,
            "url": url,
            "body": "",
            "published_at": "",
            "extra": {"fetch_status": "fetched",
                      "document_hash": hashlib.sha256(raw).hexdigest(),
                      "bytes": len(raw)},
        })
    return items


FETCHERS: dict[str, Callable[[dict[str, Any], int], list[dict[str, Any]]]] = {
    "github_releases": _fetch_github_releases,
    "github_search": _fetch_github_search,
    "reddit": _fetch_reddit,
    "hn_search": _fetch_hn,
    "rss": _fetch_rss,
    "web_official": _fetch_web_official,
}


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true",
                    help="Write notes and observations. Without it, nothing is persisted.")
    ap.add_argument("--source", default="", help="Only run this source id.")
    ap.add_argument("--json", action="store_true", help="Emit a machine-readable summary.")
    args = ap.parse_args()

    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.error("cannot read %s: %s", CONFIG, exc)
        return 2

    doctrine = cfg.get("doctrine", {})
    cap = int(doctrine.get("max_items_per_source_per_run", 25))
    denylist = cfg.get("evasion_denylist", []) if doctrine.get("drop_evasion_content", True) else []
    out = cfg.get("outputs", {})
    kroot = _REPO / out.get("knowledge_root", "docs/autonomous/knowledge")
    obs_path = _REPO / out.get("observations_jsonl", "data/strategy/learning_observations.jsonl")
    state_path = _REPO / out.get("state_json", "data/strategy/knowledge_ingest_state.json")

    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        state = {"seen": {}}
    seen: dict[str, str] = state.setdefault("seen", {})

    summary: dict[str, Any] = {"ts": _utc(), "mode": "apply" if args.apply else "dry_run",
                               "sources": {}, "new_items": 0, "dropped_evasion": 0,
                               "flagged_injection": 0}
    new_notes: list[dict[str, Any]] = []

    for src in cfg.get("sources", []):
        sid = src.get("id", "?")
        if args.source and sid != args.source:
            continue
        if not src.get("enabled", True):
            continue
        kind = src.get("kind", "")
        fetch = FETCHERS.get(kind)
        if fetch is None:
            log.warning("unknown kind %r for source %s; skipped", kind, sid)
            continue

        log.info("---- %s (%s, trust=%s) ----", sid, kind, src.get("trust"))
        try:
            raw_items = fetch(src, cap)
        except Exception as exc:  # noqa: BLE001 - one bad source must not kill the run
            log.warning("  fetcher raised: %s", exc)
            summary["sources"][sid] = {"error": str(exc)[:200]}
            continue

        s_new = s_dup = s_drop = s_flag = 0
        for it in raw_items:
            blob = f"{it.get('title','')}\n{it.get('url','')}\n{it.get('body','')}"
            h = hashlib.sha256(blob.encode("utf-8", errors="replace")).hexdigest()[:16]
            if h in seen:
                s_dup += 1
                continue
            hit = _is_evasion(blob, denylist)
            if hit:
                s_drop += 1
                log.info("  dropped (evasion:%s): %s", hit, (it.get("title") or "")[:70])
                seen[h] = "dropped_evasion"
                continue
            title, f1 = _sanitize(it.get("title", ""), limit=240)
            body, f2 = _sanitize(it.get("body", ""))
            if f1 or f2:
                s_flag += 1
            note = {
                "ingested_at": _utc(),
                "source_id": sid,
                "category": src.get("category", "uncategorized"),
                "trust": src.get("trust", "COMMUNITY_UNVERIFIED"),
                "source_url": it.get("url", ""),
                "retrieved_at": _utc(),
                "published_at": it.get("published_at", ""),
                "summary": title,
                "excerpt": body,
                "extra": it.get("extra", {}),
                "content_hash": h,
                "looked_like_injection": bool(f1 or f2),
                "requires_human_review": src.get("trust") != "OFFICIAL",
                "may_inform_hard_gate": src.get("trust") == "OFFICIAL",
            }
            new_notes.append(note)
            seen[h] = sid
            s_new += 1

        log.info("  new=%d dup=%d dropped=%d injection_flagged=%d", s_new, s_dup, s_drop, s_flag)
        summary["sources"][sid] = {"new": s_new, "duplicate": s_dup,
                                   "dropped_evasion": s_drop, "injection_flagged": s_flag,
                                   "fetched": len(raw_items)}
        summary["new_items"] += s_new
        summary["dropped_evasion"] += s_drop
        summary["flagged_injection"] += s_flag

    if args.apply and new_notes:
        day = datetime.now(timezone.utc).strftime("%Y%m%d")
        for note in new_notes:
            d = kroot / note["source_id"]
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{day}_{note['content_hash']}.json").write_text(
                json.dumps(note, ensure_ascii=False, indent=2), encoding="utf-8")
        obs_path.parent.mkdir(parents=True, exist_ok=True)
        with obs_path.open("a", encoding="utf-8") as fh:
            for note in new_notes:
                fh.write(json.dumps({
                    "ts": note["ingested_at"],
                    # Level 1 = observation only. Promotion to hypothesis/strategy
                    # is a separate human-gated step; this module never bumps strategy.
                    "level": 1,
                    "text": f"[{note['trust']}] {note['source_id']}: {note['summary']}",
                    "evidence": {
                        "source_url": note["source_url"],
                        "trust": note["trust"],
                        "category": note["category"],
                        "content_hash": note["content_hash"],
                        "requires_human_review": note["requires_human_review"],
                        "data_source": "EXTERNAL_KNOWLEDGE",
                    },
                }, ensure_ascii=False) + "\n")
        state["updated_at"] = _utc()
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        log.info("wrote %d notes under %s", len(new_notes), kroot)
    elif new_notes:
        log.info("dry run — %d new items would be stored", len(new_notes))

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
