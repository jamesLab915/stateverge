"""把发布包上传到《名作背后》YouTube 频道。

安全策略：默认 unlisted（不公开），public 被禁用，审片后在 YouTube Studio 手动发布。
复用仓库已有的 OAuth：client_secrets.json + data/youtube/token_mingzuo.json。

用法：
  # 先一次性授权（创建并选择 名作背后 频道）：
  ../.venv/bin/python ../scripts/nyc_auto/youtube_auth_mingzuo.py
  # 再上传：
  ../.venv/bin/python youtube_upload.py 蒙娜丽莎 睡莲 星夜
  ../.venv/bin/python youtube_upload.py --all
"""
import json
import os
import sys
from datetime import datetime, timezone

import config

os.chdir(config.PROJECT_ROOT)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
ALLOWED_PRIVACY = {"private", "unlisted"}
REGISTRY = "output/_upload_registry.json"


def _client():
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as e:
        raise RuntimeError(
            "缺少 Google API 库。请用仓库 .venv：../.venv/bin/python，"
            "或 pip install google-api-python-client google-auth-oauthlib"
        ) from e

    token = config.YT_TOKEN_PATH
    if not token.is_file():
        raise FileNotFoundError(
            f"未找到频道令牌：{token}\n请先运行：.venv/bin/python scripts/nyc_auto/youtube_auth_mingzuo.py"
        )
    creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds.valid:
        raise RuntimeError("令牌无效，请重新运行 youtube_auth_mingzuo.py")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _load_registry() -> dict:
    if os.path.isfile(REGISTRY):
        try:
            return json.load(open(REGISTRY, encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"uploads": []}


def _save_registry(data: dict) -> None:
    os.makedirs("output", exist_ok=True)
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    json.dump(data, open(REGISTRY, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def upload_package(youtube, artwork_cn: str, privacy: str, dry_run: bool = False) -> dict:
    pkg = os.path.join("output", artwork_cn)
    video = os.path.join(pkg, "final.mp4")
    thumb = os.path.join(pkg, "thumbnail.jpg")
    meta_path = os.path.join(pkg, "youtube_metadata.json")
    if not (os.path.isfile(video) and os.path.isfile(meta_path)):
        return {"status": "skipped", "artwork": artwork_cn, "reason": "missing final.mp4 / metadata"}

    meta = json.load(open(meta_path, encoding="utf-8"))
    body = {
        "snippet": {
            "title": str(meta.get("youtube_title", artwork_cn))[:100],
            "description": str(meta.get("youtube_description", ""))[:5000],
            "tags": [str(t) for t in (meta.get("youtube_tags") or [])][:30],
            "categoryId": str(meta.get("category_id") or config.YT_CATEGORY_ID),
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    if dry_run:
        return {"status": "dry_run", "artwork": artwork_cn, "title": body["snippet"]["title"], "privacy": privacy}

    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(video, chunksize=-1, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = str((resp or {}).get("id") or "")
    if not vid:
        return {"status": "failed", "artwork": artwork_cn, "error": "empty video id"}

    thumb_ok = True
    if os.path.isfile(thumb):
        try:
            youtube.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb, mimetype="image/jpeg")).execute()
        except Exception as e:
            thumb_ok = False
            print(f"  ⚠ 封面上传失败：{e}")

    url = f"https://www.youtube.com/watch?v={vid}"
    reg = _load_registry()
    reg["uploads"] = [u for u in reg.get("uploads", []) if u.get("artwork") != artwork_cn]
    reg["uploads"].append({
        "artwork": artwork_cn, "video_id": vid, "url": url, "privacy": privacy,
        "title": body["snippet"]["title"], "thumbnail_uploaded": thumb_ok,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    })
    _save_registry(reg)
    print(f"  ✓ 已上传（{privacy}）：{url}")
    return {"status": "uploaded", "artwork": artwork_cn, "video_id": vid, "url": url}


def main(argv: list[str]) -> int:
    privacy = "unlisted"
    if "--private" in argv:
        privacy = "private"
    if "--public" in argv:
        print("❌ 安全起见禁止直接 public 上传。请上传 unlisted/private 后在 Studio 手动发布。")
        return 2
    if privacy not in ALLOWED_PRIVACY:
        return 2
    dry = "--dry-run" in argv
    names = [a for a in argv if not a.startswith("-")]
    if "--all" in argv:
        names = sorted(d for d in os.listdir("output")
                       if os.path.isfile(os.path.join("output", d, "final.mp4")))
    if not names:
        print("用法：python youtube_upload.py [--private|--dry-run] 作品名 ... | --all")
        return 1

    youtube = None if dry else _client()
    results = []
    for name in names:
        print(f"\n▶ {name}")
        results.append(upload_package(youtube, name, privacy, dry_run=dry))
    ok = sum(1 for r in results if r.get("status") in ("uploaded", "dry_run"))
    print(f"\n完成 {ok}/{len(names)}（privacy={privacy}{' DRY-RUN' if dry else ''}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
