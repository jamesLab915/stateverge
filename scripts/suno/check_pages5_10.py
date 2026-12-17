#!/usr/bin/env python3
"""Sample pages 3-12 to find valentines/summer/autumn gdp patterns."""
import base64, json, sys, time, requests
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
API_BASE = "https://studio-api-prod.suno.com/api"

def fresh_token():
    p = json.dumps({"timestamp": int(time.time()*1000)}).encode()
    return json.dumps({"token": base64.b64encode(p).decode()})

def capture_auth():
    captured = {}
    for n in ("SingletonLock","SingletonCookie","SingletonSocket"):
        (PROFILE_DIR/n).unlink(missing_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(user_data_dir=str(PROFILE_DIR),
            headless=False, args=["--disable-blink-features=AutomationControlled"])
        page = ctx.new_page()
        page.on("request", lambda r: captured.update(r.headers)
                if "feed/v3" in r.url and r.headers.get("authorization") else None)
        page.goto("https://suno.com/me", wait_until="domcontentloaded", timeout=60000)
        time.sleep(2)
        try: page.locator("text=Songs").first.click(timeout=3000); time.sleep(1.5)
        except: pass
        deadline = time.time()+30
        while time.time()<deadline:
            if captured.get("authorization"): break
            time.sleep(0.5)
        ctx.close()
    return captured

auth = capture_auth()
uid = requests.get(f"{API_BASE}/session/", headers={
    **{k:v for k,v in auth.items() if k.lower() in ("authorization","cookie","device-id","user-agent")},
    "browser-token": fresh_token(), "content-type": "application/json"
}, timeout=15).json()["user"]["id"]

sess = requests.Session()
payload = {"cursor":None,"limit":50,"filters":{
    "disliked":"False","trashed":"False",
    "fromStudioProject":{"presence":"False"},"stem":{"presence":"False"},
    "user":{"presence":"True","userId":uid}}}

def hdrs():
    h = {k:v for k,v in auth.items() if k.lower() in ("authorization","cookie","device-id","user-agent")}
    h["browser-token"] = fresh_token()
    h["content-type"] = "application/json"
    return h

cursor = None
for pg in range(1, 13):
    payload["cursor"] = cursor
    data = sess.post(f"{API_BASE}/feed/v3", headers=hdrs(), json=payload, timeout=30).json()
    clips = data.get("clips", [])
    cursor = data.get("next_cursor")
    if 3 <= pg <= 12:
        print(f"\n=== Page {pg} (first 3 clips) ===")
        for c in clips[:3]:
            gdp = (c.get("metadata") or {}).get("gpt_description_prompt","")[:80]
            print(f"  {c.get('created_at','')[:19]} | {c.get('title','')[:25]} | gdp={gdp!r}")
    if not data.get("has_more"): break
    time.sleep(0.3)
