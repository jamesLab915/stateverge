#!/bin/bash
# Upload StateVerge Music 国语 banner (API) + open Studio for avatar
set -euo pipefail
cd /Users/ziweizhang/StateVerge
PY="${STATEVERGE_PYTHON:-/Users/ziweizhang/StateVerge/.venv_audio/bin/python3}"
ART_SCRIPT=scripts/nyc_auto/set_music_zh_channel_art.py
AVATAR="$PWD/assets/branding/stateverge_music_zh_channel/stateverge_music_zh_avatar_800x800.png"
CHANNEL_ID=UCeeXHRwdNaw59TPkNSrMGKQ

echo "== 1/3 Generate art (if missing) =="
"$PY" "$ART_SCRIPT" --generate-only

echo ""
echo "== 2/3 Upload banner + YouTube watermark via API =="
"$PY" "$ART_SCRIPT" --banner --youtube-watermark

echo ""
echo "== 3/3 Avatar (Studio) =="
echo "Opening YouTube Studio profile page + avatar file..."
open "https://studio.youtube.com/channel/${CHANNEL_ID}/editing/profile"
open -R "$AVATAR"
echo ""
echo "== 4/4 Channel NAME (Studio only — API cannot rename) =="
"$PY" scripts/nyc_auto/open_music_zh_studio_rename.py --open
