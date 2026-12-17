#!/bin/bash
# One-shot re-authorization of ALL StateVerge YouTube channel tokens.
# Run AFTER publishing the OAuth app to "In production" (project: statevergemusic),
# so the refresh tokens issued here no longer expire every 7 days.
#
# Each step opens a browser for Google consent — pick the matching channel's
# Google account, click through the "unverified app" warning (Advanced → Continue).
#
#   cd ~/StateVerge && bash scripts/nyc_auto/reauth_all_youtube.sh
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
PY=".venv/bin/python3"
SECRETS=".secrets/youtube/client_secrets.json"

run() {  # label  cmd...
  local label="$1"; shift
  echo ""
  echo "============================================================"
  echo "  $label  —  浏览器会弹出，请选对应频道账号并同意"
  echo "============================================================"
  "$@"
  echo "  [$label] done (exit $?)"
  echo "  下一步前按 Enter 继续 …"; read -r _
}

run "StateVerge Music"        "$PY" scripts/nyc_auto/youtube_auth_music.py
run "StateVerge NYC"          "$PY" scripts/nyc_auto/youtube_auth_init.py --client-secrets "$SECRETS" --token data/youtube/token.json
run "Music 国语"              "$PY" scripts/nyc_auto/youtube_auth_music_zh.py
run "PD Classic"              "$PY" scripts/nyc_auto/youtube_auth_public_domain_classic.py
run "NYC Shorts"              "$PY" scripts/nyc_auto/youtube_auth_nyc_shorts.py
run "Deep Focus Lab (Sleep)"  "$PY" scripts/nyc_auto/youtube_auth_sleep.py

echo ""
echo "✅ 全部重授权完成。发布到正式后，这些 token 不再 7 天过期。"
