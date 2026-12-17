#!/usr/bin/env python3
"""Sample clips from pages 15-50 to find valentines/summer/autumn gpt_description_prompt patterns."""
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

def hdrs(base):
    h = {k:v for k,v in base.items() if k.lower() in
         ("authorization","cookie","device-id","referer","user-agent")}
    h["browser-token"] = fresh_token()
    h["content-type"] = "application/json"
    return h

auth = capture_auth()
uid = requests.get(f"{API_BASE}/session/", headers=hdrs(auth), timeout=15).json()["user"]["id"]

sess = requests.Session()
payload = {"cursor":None,"limit":50,"filters":{
    "disliked":"False","trashed":"False",
    "fromStudioProject":{"presence":"False"},"stem":{"presence":"False"},
    "user":{"presence":"True","userId":uid}}}

# Navigate to pages 15-20 (autumn/summer area based on timing)
cursor = None
for pg in range(1, 21):
    data = sess.post(f"{API_BASE}/feed/v3", headers=hdrs(auth), json=payload, timeout=30).json()
    clips = data.get("clips", [])
    cursor = data.get("next_cursor")
    payload["cursor"] = cursor
    if pg >= 15:
        print(f"\n=== Page {pg} ===")
        for c in clips[:5]:
            gdp = (c.get("metadata") or {}).get("gpt_description_prompt","")
            print(f"  {c.get('created_at','')} | {c.get('title','')[:30]} | gdp[:100]={gdp[:100]!r}")
    if not data.get("has_more"): break
    time.sleep(0.3)
