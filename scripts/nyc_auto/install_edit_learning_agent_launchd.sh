#!/bin/zsh
# Install / uninstall weekly edit learning LaunchAgent.
set -euo pipefail
REPO="/Users/ziweizhang/StateVerge"
PLIST_SRC="$REPO/scripts/launchd/com.stateverge.edit_learning_agent.plist"
LABEL="com.stateverge.edit_learning_agent"
DEST="$HOME/Library/LaunchAgents/${LABEL}.plist"

usage() {
  echo "Usage: $0 --install | --uninstall | --status"
}

cmd="${1:-}"
case "$cmd" in
  --install)
    chmod +x "$REPO/scripts/nyc_auto/run_edit_learning_agent.sh"
    mkdir -p "$HOME/Library/LaunchAgents" \
      /Users/ziweizhang/StateVerge_Control_Center/logs \
      "$REPO/data/edit_agent/inbox" \
      "$REPO/data/edit_agent/models/backups"
    cp -f "$PLIST_SRC" "$DEST"
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$DEST"
    launchctl enable "gui/$(id -u)/$LABEL" 2>/dev/null || true
    echo "installed $DEST (daily 08:00 FULL autonomy cycle)"
    ;;
  --uninstall)
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    rm -f "$DEST"
    echo "uninstalled $LABEL"
    ;;
  --status)
    launchctl print "gui/$(id -u)/$LABEL" 2>&1 | head -40 || echo "not loaded"
    ;;
  *)
    usage
    exit 2
    ;;
esac
