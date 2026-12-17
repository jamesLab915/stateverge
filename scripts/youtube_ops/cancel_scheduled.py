#!/usr/bin/env python3
"""Cancel pending scheduled publishes on a channel.

Videos already uploaded with a publishAt time go public on YouTube's clock,
so stopping the local scheduler does not stop them. This clears the schedule
and leaves each video private until someone publishes it deliberately.

  python3 scripts/youtube_ops/cancel_scheduled.py            # dry run
  python3 scripts/youtube_ops/cancel_scheduled.py --apply
"""
from __future__ import annotations

import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

ROOT = Path(__file__).resolve().parents[2]
KEEP = ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", type=Path, default=ROOT / "data/youtube/token.json")
    ap.add_argument("--log", type=Path,
                    default=ROOT / "data/youtube/cancelled_schedules.jsonl")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    creds = Credentials.from_authorized_user_info(json.loads(a.token.read_text()))
    if not creds.valid:
        creds.refresh(Request()); a.token.write_text(creds.to_json())
    writable = {"https://www.googleapis.com/auth/youtube"} & set(creds.scopes or [])
    if a.apply and not writable:
        sys.exit("token has no write scope. Run: youtube_auth_init.py --scopes admin")

    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    c = yt.channels().list(part="snippet,contentDetails", mine=True).execute()["items"][0]
    print(f"[channel] {c['snippet']['title']}")

    up = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=up,
                                    maxResults=50, pageToken=page).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        page = r.get("nextPageToken")
        if not page:
            break

    sched = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,status", id=",".join(ids[i:i + 50])).execute()
        for v in r["items"]:
            if v["status"].get("publishAt"):
                sched.append(v)
    sched.sort(key=lambda v: v["status"]["publishAt"])

    print(f"[found] {len(sched)} scheduled")
    for v in sched:
        print(f"  {v['status']['publishAt']}  {v['snippet']['title'][:50]}")
    if not sched:
        return 0
    if not a.apply:
        print("\n(dry run; pass --apply to cancel)")
        return 0

    a.log.parent.mkdir(parents=True, exist_ok=True)
    ok = 0
    with a.log.open("a", encoding="utf-8") as lg:
        for v in sched:
            st = v["status"]
            prior = {"privacyStatus": st["privacyStatus"], "publishAt": st["publishAt"]}
            for k in KEEP:
                if k in st:
                    prior[k] = st[k]
            lg.write(json.dumps({
                "id": v["id"], "title": v["snippet"]["title"],
                "prior_status": prior,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }, ensure_ascii=False) + "\n")
            lg.flush()
            # omitting publishAt clears the schedule; privacy stays private
            new = {k: prior[k] for k in KEEP if k in prior}
            new["privacyStatus"] = "private"
            try:
                yt.videos().update(part="status",
                                   body={"id": v["id"], "status": new}).execute()
                ok += 1
                print(f"  cancelled {v['id']}")
            except HttpError as ex:
                print(f"  FAIL {v['id']}: {ex}")
    print(f"\n[done] {ok} schedules cancelled; videos left private")
    print(f"[done] log: {a.log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
