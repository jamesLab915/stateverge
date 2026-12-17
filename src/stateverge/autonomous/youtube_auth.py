"""YouTube OAuth load/refresh + error classification (publisher degrade, not offline)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root

_NYC = repo_root() / "scripts" / "nyc_auto"
if str(_NYC) not in sys.path:
    sys.path.insert(0, str(_NYC))
_SCRIPTS = repo_root() / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


class YoutubeAuthError(Exception):
    def __init__(self, kind: str, message: str, *, reauth_required: bool = False):
        super().__init__(message)
        self.kind = kind
        self.reauth_required = reauth_required
        self.message = message


def classify_oauth_error(exc: BaseException) -> dict[str, Any]:
    text = f"{type(exc).__name__}: {exc}"
    low = text.lower()
    kind = "oauth_other"
    reauth = False
    if "invalid_grant" in low or "token has been expired or revoked" in low:
        kind = "token_expired_or_revoked"
        reauth = True
    elif "access_denied" in low:
        kind = "access_denied"
        reauth = True
    elif "insufficientpermissions" in low or "insufficient permission" in low or "accessnotconfigured" in low:
        kind = "scope_or_api_disabled"
        reauth = "analytics" in low or "scope" in low
    elif "quota" in low or "ratelimit" in low or "rate limit" in low:
        kind = "quota"
    elif "client_secrets" in low or "missing token" in low or "filenotfound" in low:
        kind = "credential_missing"
        reauth = True
    elif "api has not been used" in low or "has not been used in project" in low or "accessnotconfigured" in low:
        kind = "api_disabled"
    return {
        "kind": kind,
        "message": text[:800],
        "reauth_required": reauth,
        "attention": "NEEDS_ACCOUNT_REAUTH" if reauth else f"YOUTUBE_{kind.upper()}",
    }


def get_youtube_credentials(*, write_refreshed: bool = True):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from youtube_scopes import SCOPES
    from youtube_token_paths import resolve_client_secrets, resolve_long_form_upload_token

    token_path, warns = resolve_long_form_upload_token(None)
    secrets = resolve_client_secrets(None)
    if not token_path.is_file():
        raise YoutubeAuthError("credential_missing", f"missing token: {token_path}", reauth_required=True)
    if not secrets.is_file():
        raise YoutubeAuthError("credential_missing", f"missing client_secrets: {secrets}", reauth_required=True)
    # Read the scopes the token was actually granted. Passing a fixed SCOPES
    # list here overrides them on the credentials object, and the refresh below
    # then writes that downgrade back to disk - silently stripping any wider
    # grant (youtube, yt-analytics.readonly) the token was authorized with.
    try:
        import json as _json
        stored = _json.loads(token_path.read_text(encoding="utf-8")).get("scopes")
    except Exception:
        stored = None
    creds = Credentials.from_authorized_user_file(str(token_path), stored or SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                if write_refreshed:
                    token_path.write_text(creds.to_json(), encoding="utf-8")
            except Exception as exc:
                info = classify_oauth_error(exc)
                raise YoutubeAuthError(info["kind"], info["message"], reauth_required=info["reauth_required"]) from exc
        else:
            raise YoutubeAuthError("token_expired_or_revoked", "token invalid and no refresh", reauth_required=True)
    return creds, token_path, secrets, warns


def build_youtube_service():
    from googleapiclient.discovery import build

    creds, token_path, secrets, warns = get_youtube_credentials()
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    return yt, {
        "token_path": str(token_path),
        "client_secrets": str(secrets),
        "warnings": warns,
        "scopes": list(creds.scopes or []),
    }


def auth_health() -> dict[str, Any]:
    try:
        yt, meta = build_youtube_service()
        ch = yt.channels().list(part="id,snippet", mine=True).execute()
        items = ch.get("items") or []
        return {
            "ok": bool(items),
            "publisher": "ONLINE" if items else "DEGRADED",
            "channel_id": items[0]["id"] if items else None,
            "channel_title": (items[0].get("snippet") or {}).get("title") if items else None,
            **meta,
        }
    except YoutubeAuthError as exc:
        return {
            "ok": False,
            "publisher": "NEEDS_ACCOUNT_REAUTH" if exc.reauth_required else "DEGRADED",
            "attention": "NEEDS_ACCOUNT_REAUTH" if exc.reauth_required else exc.kind,
            "error": exc.message,
            "kind": exc.kind,
        }
    except Exception as exc:
        info = classify_oauth_error(exc)
        return {
            "ok": False,
            "publisher": "NEEDS_ACCOUNT_REAUTH" if info["reauth_required"] else "DEGRADED",
            **info,
        }
