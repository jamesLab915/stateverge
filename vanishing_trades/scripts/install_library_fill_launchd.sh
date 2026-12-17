#!/usr/bin/env bash
# 安装 LaunchAgent：每 3 分钟强制检查并补库（不依赖 Cursor/Terminal 会话）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.stateverge.vanishing-trades.library-fill"
PLIST="${HOME}/Library/LaunchAgents/${LABEL}.plist"
TARGET="${1:-300}"
PER_QUERY="${2:-12}"
INTERVAL="${3:-180}"
MAX_ROUND="${4:-20}"

mkdir -p "${HOME}/Library/LaunchAgents" "${ROOT}/logs"

cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>${LABEL}</string>
  <key>WorkingDirectory</key>
  <string>${ROOT}</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>${ROOT}/scripts/ensure_library_fill.sh</string>
    <string>${TARGET}</string>
    <string>${PER_QUERY}</string>
    <string>${MAX_ROUND}</string>
  </array>
  <key>StartInterval</key>
  <integer>${INTERVAL}</integer>
  <key>RunAtLoad</key>
  <true/>
  <key>StandardOutPath</key>
  <string>${ROOT}/logs/launchd_library_fill.log</string>
  <key>StandardErrorPath</key>
  <string>${ROOT}/logs/launchd_library_fill.log</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
</dict>
</plist>
EOF

chmod +x "${ROOT}/scripts/ensure_library_fill.sh"

launchctl bootout "gui/$(id -u)/${LABEL}" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
launchctl enable "gui/$(id -u)/${LABEL}" 2>/dev/null || true
launchctl kickstart -k "gui/$(id -u)/${LABEL}" 2>/dev/null || launchctl start "${LABEL}" 2>/dev/null || true

echo "已安装并启动 LaunchAgent：${LABEL}"
echo "  目标: ${TARGET} 条，每 ${INTERVAL}s 检查，单轮最多 ${MAX_ROUND} 条"
echo "  日志: ${ROOT}/logs/ensure_library_fill.log"
echo "  状态: launchctl print gui/$(id -u)/${LABEL}"
echo ""
echo "卸载: launchctl bootout gui/$(id -u)/${LABEL}"
