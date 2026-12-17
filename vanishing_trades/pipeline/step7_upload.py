"""Step 7 —— 上传到 YouTube（Data API v3）。

首次运行会打开浏览器做 OAuth 授权，token 缓存到
config/youtube_token.json，之后免交互。
"""

from __future__ import annotations

import json
from pathlib import Path

from config import settings
from pipeline.log import get_logger

log = get_logger("step7_upload")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
TOKEN_PATH = settings.root / "config" / "youtube_token.json"


def _get_service():
    try:
        from google.auth.transport.requests import Request  # type: ignore
        from google.oauth2.credentials import Credentials  # type: ignore
        from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore
        from googleapiclient.discovery import build  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "缺少 Google API 库，请 `pip install -r requirements.txt`"
        ) from exc

    if not settings.youtube_client_secrets:
        raise RuntimeError("未设置 YOUTUBE_CLIENT_SECRETS 环境变量。")

    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                settings.youtube_client_secrets, SCOPES
            )
            creds = flow.run_local_server(port=0)
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def run(
    video_path: str | Path,
    metadata_path: str | Path,
    privacy_status: str | None = None,
) -> str:
    """上传视频，返回 YouTube videoId。"""
    from googleapiclient.http import MediaFileUpload  # type: ignore

    video_path = Path(video_path)
    if not video_path.exists():
        raise RuntimeError(f"找不到成片：{video_path}")

    meta = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    privacy = (privacy_status or meta.get("privacyStatus") or settings.youtube_privacy).strip().lower()
    snippet = {
        "title": meta["title"],
        "description": meta.get("description", ""),
        "tags": meta.get("tags", []),
        "categoryId": meta.get("categoryId", settings.youtube_category_id),
    }
    if meta.get("defaultLanguage"):
        snippet["defaultLanguage"] = meta["defaultLanguage"]
    body = {
        "snippet": snippet,
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    service = _get_service()
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)

    log.info("开始上传 %s（privacy=%s）…", video_path.name, privacy)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            log.info("上传进度 %d%%", int(status.progress() * 100))

    video_id = response["id"]
    log.info("上传完成：https://youtu.be/%s", video_id)
    return video_id


def update_video_privacy(video_id: str, privacy_status: str) -> None:
    """更新 YouTube 视频 privacyStatus（保留 title/description/tags/categoryId）。"""
    privacy = privacy_status.strip().lower()
    if privacy not in ("private", "unlisted", "public"):
        raise ValueError(f"无效 privacy_status：{privacy_status}")

    service = _get_service()
    response = service.videos().list(part="snippet,status", id=video_id).execute()
    items = response.get("items") or []
    if not items:
        raise RuntimeError(f"找不到 YouTube 视频：{video_id}")

    item = items[0]
    snippet = item["snippet"]
    body = {
        "id": video_id,
        "snippet": {
            "title": snippet["title"],
            "description": snippet.get("description", ""),
            "tags": snippet.get("tags", []),
            "categoryId": snippet.get("categoryId", settings.youtube_category_id),
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": item["status"].get("selfDeclaredMadeForKids", False),
        },
    }
    service.videos().update(part="snippet,status", body=body).execute()
    log.info("已更新隐私状态：%s -> %s", video_id, privacy)


def upload_thumbnail(video_id: str, thumbnail_path: str | Path) -> None:
    """上传 YouTube 缩略图（需已 OAuth 且视频已上传）。"""
    from googleapiclient.http import MediaFileUpload  # type: ignore

    path = Path(thumbnail_path)
    if not path.exists():
        raise RuntimeError(f"找不到缩略图：{path}")

    service = _get_service()
    media = MediaFileUpload(str(path), mimetype="image/jpeg", resumable=False)
    service.thumbnails().set(videoId=video_id, media_body=media).execute()
    log.info("缩略图已上传：%s -> %s", path.name, video_id)
