#!/usr/bin/env bash
# Install LaunchAgent: auto-ingest OsmoAction / Untitled / SD_Card → DJI_素材库.

set -u

STATEVERGE_ROOT="${STATEVERGE_ROOT:-$HOME/StateVerge}"
LOG_DIR="${STATEVERGE_ROOT}/logs/system"
LA_DIR="${HOME}/Library/LaunchAgents"
LABEL="com.stateverge.dji_sd_card_ingest"
PLIST_NAME="${LABEL}.plist"
DOMAIN="gui/$(id -u)"
TEMPLATE="${STATEVERGE_ROOT}/scripts/launchd/${PLIST_NAME}"

mkdir -p "${LOG_DIR}"

usage() {
  cat <<'EOF'
Usage: install_dji_sd_card_ingest_launchd.sh --install | --uninstall | --status | --run-once

  --install    Write LaunchAgent (poll every 60s), bootstrap for current user
  --uninstall  Bootout and remove plist
  --status     Show launchctl print
  --run-once   Run the ingest script once in the foreground
EOF
}

do_install() {
  mkdir -p "${LA_DIR}" "${LOG_DIR}"
  if [[ ! -f "${TEMPLATE}" ]]; then
    echo "ERROR: missing template ${TEMPLATE}" >&2
    exit 1
  fi
  /bin/cp -f "${TEMPLATE}" "${LA_DIR}/${PLIST_NAME}"
  echo "Wrote ${LA_DIR}/${PLIST_NAME}"

  /bin/launchctl bootout "${DOMAIN}" "${LA_DIR}/${PLIST_NAME}" 2>/dev/null || true
  /bin/launchctl bootstrap "${DOMAIN}" "${LA_DIR}/${PLIST_NAME}" || {
    echo "WARN: bootstrap failed; trying legacy load" >&2
    /bin/launchctl load -w "${LA_DIR}/${PLIST_NAME}" 2>/dev/null || true
  }
  echo "Installed ${LABEL} (StartInterval=60s)."
  echo "Watches: /Volumes/OsmoAction  /Volumes/Untitled  /Volumes/SD_Card"
  echo "Dest:    /Volumes/SV_BACKUP/DJI_素材库 (fallback SV_CACHE, then SV_TRANSFER)"
  echo "Logs:    ${LOG_DIR}/dji_sd_card_ingest.log"
}

do_uninstall() {
  /bin/launchctl bootout "${DOMAIN}" "${LA_DIR}/${PLIST_NAME}" 2>/dev/null || \
    /bin/launchctl unload "${LA_DIR}/${PLIST_NAME}" 2>/dev/null || true
  rm -f "${LA_DIR}/${PLIST_NAME}"
  echo "Removed ${LABEL}"
}

do_status() {
  echo "=== ${LABEL} ==="
  /bin/launchctl print "${DOMAIN}/${LABEL}" 2>&1 || echo "(not loaded)"
  echo
  echo "=== recent log ==="
  if [[ -f "${LOG_DIR}/dji_sd_card_ingest.log" ]]; then
    tail -n 20 "${LOG_DIR}/dji_sd_card_ingest.log"
  else
    echo "(no log yet)"
  fi
}

do_run_once() {
  local py="${STATEVERGE_ROOT}/.venv/bin/python3"
  [[ -x "$py" ]] || py="/usr/bin/python3"
  exec "$py" "${STATEVERGE_ROOT}/scripts/media/import_dji_sd_cards_to_library.py" "$@"
}

main() {
  if [[ $# -lt 1 ]]; then
    usage
    exit 1
  fi
  case "$1" in
    --install) do_install ;;
    --uninstall) do_uninstall ;;
    --status) do_status ;;
    --run-once) shift; do_run_once "$@" ;;
    *) usage; exit 1 ;;
  esac
}

main "$@"
