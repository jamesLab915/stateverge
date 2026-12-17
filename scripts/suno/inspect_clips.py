#!/usr/bin/env python3
"""Inspect Suno clips to understand timestamp and title patterns for categorization."""
import base64, json, sys, time, requests
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
API_BASE = "https://studio-api-prod.suno.com/api"

def fresh_token():
    payload = json.dumps({"timestamp": int(time.time()*1000)}).encode()
    return json.dumps({"token": base64.b64encode(payload).decode()})

def capture_auth():
    captured = {}
    for n in ("SingletonLock","SingletonCookie","SingletonSocket"):
        (PROFILE_DIR/n).unlink(missing_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False,
            args=["--disable-blink-features=AutomationControlled"])
        page = ctx.new_page()
        page.on("request", lambda r: captured.update(r.headers) if "feed/v3" in r.url and r.headers.get("authorization") else None)
        page.goto("https://suno.com/me", wait_until="domcontentloaded", timeout=60000)
        time.sleep(2)
        try: page.locator("text=Songs").first.click(timeout=3000); time.sleep(1.5)
        except: pass
        deadline = time.time() + 30
        while time.time() < deadline:
            if captured.get("authorization"): break
            time.sleep(0.5)
        ctx.close()
    return captured

def make_headers(base):
    h = {k:v for k,v in base.items() if k.lower() in
         ("authorization","cookie","device-id","referer","user-agent")}
    h["browser-token"] = fresh_token()
    h["content-type"] = "application/json"
    return h

auth = capture_auth()
uid = requests.get(f"{API_BASE}/session/", headers=make_headers(auth), timeout=15).json()["user"]["id"]

# Fetch first 2 pages to see samples
sess = requests.Session()
payload = {"cursor": None, "limit": 50, "filters": {
    "disliked":"False","trashed":"False",
    "fromStudioProject":{"presence":"False"},
    "stem":{"presence":"False"},
    "user":{"presence":"True","userId":uid}}}
data = sess.post(f"{API_BASE}/feed/v3", headers=make_headers(auth), json=payload, timeout=30).json()
clips = data.get("clips", [])

print(f"=== Sample of {len(clips)} clips (newest first) ===\n")
for i, c in enumerate(clips[:30]):
    tags = (c.get("metadata") or {}).get("tags","") or ""
    title = c.get("title","")
    created = c.get("created_at","")
    print(f"[{i:02d}] {created} | {title[:50]} | tags[:80]={tags[:80]!r}")
