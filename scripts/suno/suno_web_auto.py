from pathlib import Path
from playwright.sync_api import sync_playwright
import time

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
DOWNLOAD_DIR = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

PROMPT = """
cinematic NYC ferry ambience, deep engine hum, soft water movement,
ambient instrumental, no vocals, no drums, background music for driving video
""".strip()

SUNO_URL = "https://suno.com/create"

def main():
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True,
            downloads_path=str(DOWNLOAD_DIR),
            viewport={"width": 1400, "height": 1000},
        )

        page = context.new_page()
        page.goto(SUNO_URL, wait_until="domcontentloaded")

        print("如果還沒登入，請先手動登入 Suno。登入後回到 Create 頁面。")
        input("登入完成後按 Enter 繼續...")

        # 嘗試找到 prompt 輸入框
        selectors = [
            "textarea",
            "[contenteditable='true']",
            "input[type='text']",
        ]

        prompt_box = None
        for sel in selectors:
            try:
                box = page.locator(sel).first
                box.wait_for(timeout=5000)
                prompt_box = box
                break
            except Exception:
                pass

        if prompt_box is None:
            raise RuntimeError("找不到 Prompt 輸入框，Suno 頁面可能改版了。")

        prompt_box.click()
        page.keyboard.press("Meta+A")
        page.keyboard.type(PROMPT, delay=10)

        # 嘗試點 Create / Generate
        button_candidates = [
            "button:has-text('Create')",
            "button:has-text('Generate')",
            "button:has-text('生成')",
        ]

        clicked = False
        for sel in button_candidates:
            try:
                btn = page.locator(sel).first
                btn.wait_for(timeout=5000)
                btn.click()
                clicked = True
                break
            except Exception:
                pass

        if not clicked:
            raise RuntimeError("找不到生成按鈕，請檢查頁面文字。")

        print("已提交生成，等待歌曲完成。")
        time.sleep(120)

        # 進 Library 找最近作品
        page.goto("https://suno.com/library", wait_until="domcontentloaded")
        time.sleep(10)

        print("請確認最近生成的歌曲已出現。腳本會嘗試點 Download。")

        # 嘗試點下載
        download_selectors = [
            "button:has-text('Download')",
            "text=Download",
            "button:has-text('下载')",
            "button:has-text('下載')",
        ]

        for sel in download_selectors:
            try:
                with page.expect_download(timeout=60000) as download_info:
                    page.locator(sel).first.click()
                download = download_info.value
                target = DOWNLOAD_DIR / download.suggested_filename
                download.save_as(str(target))
                print(f"下載完成: {target}")
                break
            except Exception:
                continue
        else:
            print("沒有自動點到下載。請手動點 Download，檔案仍會進入：")
            print(DOWNLOAD_DIR)

        input("完成後按 Enter 關閉瀏覽器...")
        context.close()

if __name__ == "__main__":
    main()
