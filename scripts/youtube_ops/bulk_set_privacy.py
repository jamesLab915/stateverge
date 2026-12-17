#!/usr/bin/env python3
"""Bulk-change video privacy on one channel, within the daily API quota.

Default target: videos that are public, published on/after --since, and under
--max-views. Dry-run unless --apply is passed.

videos.update costs 50 quota units and the default project allowance is 10,000
per day, so one run can only touch ~190 videos. The run is resumable: every
change is appended to a rollback log first, and videos already in that log are
skipped on the next run.

  # see what would change, touch nothing
  python3 scripts/youtube_ops/bulk_set_privacy.py

  # actually change today's batch
  python3 scripts/youtube_ops/bulk_set_privacy.py --apply

  # put everything back
  python3 scripts/youtube_ops/bulk_set_privacy.py --rollback --apply
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

ROOT = Path(__file__).resolve().parents[2]
UPDATE_COST = 50          # quota units per videos.update
DAILY_QUOTA = 10_000
# status fields that must be echoed back: anything mutable left out of an
# update is cleared by the API, so a privacy change would silently reset them
KEEP = ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids")


def log(m: str) -> None:
    print(m, flush=True)


def client(token: Path):
    creds = Credentials.from_authorized_user_info(json.loads(token.read_text()))
    if not creds.valid:
        creds.refresh(Request())
        token.write_text(creds.to_json())
    scopes = set(creds.scopes or [])
    writable = {"https://www.googleapis.com/auth/youtube",
                "https://www.googleapis.com/auth/youtube.force-ssl"} & scopes
    return build("youtube", "v3", credentials=creds, cache_discovery=False), bool(writable)


def fetch_all(yt) -> tuple[dict, list[dict]]:
    ch = yt.channels().list(part="snippet,contentDetails,statistics", mine=True).execute()
    if not ch.get("items"):
        sys.exit("no channel for this token")
    c = ch["items"][0]
    uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]

    ids, page = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads,
                                    maxResults=50, pageToken=page).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        page = r.get("nextPageToken")
        if not page:
            break

    vids = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,status,statistics",
                             id=",".join(ids[i:i + 50])).execute()
        for v in r["items"]:
            vids.append({
                "id": v["id"],
                "title": v["snippet"]["title"],
                "published": v["snippet"]["publishedAt"][:10],
                "views": int(v["statistics"].get("viewCount", 0)),
                "status": v["status"],
            })
    return c, vids


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", type=Path, default=ROOT / "data/youtube/token.json")
    ap.add_argument("--since", default="2026-08-10",
                    help="only videos published on or after this date")
    ap.add_argument("--max-views", type=int, default=1000)
    ap.add_argument("--to", default="unlisted", choices=("unlisted", "private"))
    ap.add_argument("--limit", type=int, default=190,
                    help="max updates this run (190*50 = 9500 units, under the 10k/day cap)")
    ap.add_argument("--rollback-log", type=Path,
                    default=ROOT / "data/youtube/privacy_rollback.jsonl")
    ap.add_argument("--rollback", action="store_true",
                    help="restore prior privacy from the rollback log instead")
    ap.add_argument("--apply", action="store_true", help="actually write (default: dry run)")
    a = ap.parse_args()

    yt, writable = client(a.token)
    if a.apply and not writable:
        sys.exit("token has no write scope. Re-run youtube_auth_init.py --scopes full")

    a.rollback_log.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if a.rollback_log.exists():
        for line in a.rollback_log.read_text().splitlines():
            if line.strip():
                e = json.loads(line)
                done[e["id"]] = e

    # ---------------------------------------------------------------- rollback
    if a.rollback:
        todo = [e for e in done.values() if not e.get("restored")]
        log(f"[rollback] {len(todo)} videos to restore")
        if not a.apply:
            for e in todo[:10]:
                log(f"  {e['id']}  {e['to']} -> {e['from']}  {e['title'][:50]}")
            log("\n(dry run; pass --apply)")
            return 0
        n = 0
        for e in todo[:a.limit]:
            body = {"id": e["id"], "status": dict(e["prior_status"])}
            try:
                yt.videos().update(part="status", body=body).execute()
                e["restored"] = True
                n += 1
                log(f"  restored {e['id']} -> {e['from']}")
            except HttpError as ex:
                log(f"  FAIL {e['id']}: {ex}")
        a.rollback_log.write_text(
            "".join(json.dumps(v, ensure_ascii=False) + "\n" for v in done.values()))
        log(f"[rollback] restored {n}")
        return 0

    # ---------------------------------------------------------------- forward
    ch, vids = fetch_all(yt)
    log(f"[channel] {ch['snippet']['title']}  ({len(vids)} videos)")

    since = date.fromisoformat(a.since)
    targets = [v for v in vids
               if v["status"]["privacyStatus"] == "public"
               and date.fromisoformat(v["published"]) >= since
               and v["views"] < a.max_views
               and v["id"] not in done]

    log(f"[filter] public, published >= {a.since}, views < {a.max_views}")
    log(f"[filter] {len(targets)} remaining  ({len(done)} already done)")
    if not targets:
        log("nothing to do")
        return 0

    batch = targets[:a.limit]
    log(f"[batch]  {len(batch)} this run  "
        f"(~{len(batch)*UPDATE_COST:,} units of {DAILY_QUOTA:,})")
    log(f"[batch]  {len(targets)-len(batch)} will remain for the next run\n")

    if not a.apply:
        for v in batch[:15]:
            log(f"  {v['views']:>5} views  {v['published']}  {v['title'][:56]}")
        if len(batch) > 15:
            log(f"  ... and {len(batch)-15} more")
        log("\n(dry run; pass --apply to write)")
        return 0

    ok = 0
    with a.rollback_log.open("a", encoding="utf-8") as rl:
        for i, v in enumerate(batch, 1):
            prior = {"privacyStatus": v["status"]["privacyStatus"]}
            for k in KEEP:
                if k in v["status"]:
                    prior[k] = v["status"][k]
            new = dict(prior, privacyStatus=a.to)
            # record before writing, so a crash still leaves a usable rollback
            rl.write(json.dumps({
                "id": v["id"], "title": v["title"], "views": v["views"],
                "published": v["published"], "from": prior["privacyStatus"],
                "to": a.to, "prior_status": prior,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }, ensure_ascii=False) + "\n")
            rl.flush()
            try:
                yt.videos().update(part="status",
                                   body={"id": v["id"], "status": new}).execute()
                ok += 1
                if i % 25 == 0 or i == len(batch):
                    log(f"  {i}/{len(batch)} ...")
            except HttpError as ex:
                log(f"  FAIL {v['id']}: {ex}")
                if "quotaExceeded" in str(ex):
                    log("  quota exhausted; stopping. Re-run tomorrow.")
                    break
    log(f"\n[done] {ok} changed to {a.to}")
    log(f"[done] rollback log: {a.rollback_log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
