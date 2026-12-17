#!/usr/bin/env python3
"""Show all keys of a clip and the time span of all 4448 clips."""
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

def headers(base):
    h = {k:v for k,v in base.items() if k.lower() in
         ("authorization","cookie","device-id","referer","user-agent")}
    h["browser-token"] = fresh_token()
    h["content-type"] = "application/json"
    return h

auth = capture_auth()
uid = requests.get(f"{API_BASE}/session/", headers=headers(auth), timeout=15).json()["user"]["id"]

sess = requests.Session()

# Fetch first clip - show all keys
payload = {"cursor":None,"limit":2,"filters":{
    "disliked":"False","trashed":"False",
    "fromStudioProject":{"presence":"False"},"stem":{"presence":"False"},
    "user":{"presence":"True","userId":uid}}}
data = sess.post(f"{API_BASE}/feed/v3", headers=headers(auth), json=payload, timeout=30).json()
clip = data["clips"][0]
print("=== All clip keys ===")
for k,v in clip.items():
    vstr = str(v)[:120] if not isinstance(v,dict) else json.dumps(v)[:120]
    print(f"  {k}: {vstr!r}")

meta = clip.get("metadata") or {}
print("\n=== metadata keys ===")
for k,v in meta.items():
    print(f"  {k}: {str(v)[:200]!r}")

# Now fetch last page to see oldest clips
print("\n=== Fetching last page (oldest clips) ===")
cursor = None
prev_cursor = None
page_n = 0
while True:
    payload["cursor"] = cursor
    payload["limit"] = 50
    d = sess.post(f"{API_BASE}/feed/v3", headers=headers(auth), json=payload, timeout=30).json()
    batch = d.get("clips",[])
    page_n += 1
    if not d.get("has_more"):
        print(f"Last page ({page_n}): {len(batch)} clips")
        for c in batch[-5:]:
            print(f"  {c.get('created_at','')} | {c.get('title','')[:40]} | meta_tags[:60]={(c.get('metadata') or {}).get('tags','')[:60]!r}")
        break
    cursor = d.get("next_cursor")
    if not cursor: break
    if page_n % 10 == 0: print(f"  page {page_n}...")
    time.sleep(0.3)
