#!/usr/bin/env bash
# Gaab Homelab Bootstrap — entry point
# Usage:
#   sudo ./install.sh
#   sudo ./install.sh --profile homelab
#   sudo ./install.sh --config config/local.yaml
#   sudo ./install.sh --dry-run
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"

PROFILE_OVERRIDE=""
CONFIG_PATH="$ROOT/config/default.yaml"
DRY_RUN=0
FORCE=0

usage() {
  cat <<EOF
Gaab Homelab Bootstrap — Debian 13 provisioning

Usage:
  sudo ./install.sh
  sudo ./install.sh --profile homelab
  sudo ./install.sh --config config/local.yaml
  sudo ./install.sh --dry-run
  sudo ./install.sh --force

Options:
  --profile NAME     minimal|desktop|homelab|full
  --config PATH      YAML config (default: config/default.yaml)
  --force            Re-run modules even if marked done
  --dry-run          Show module plan only
  -h, --help         This help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile) PROFILE_OVERRIDE="${2:-}"; shift 2 ;;
    --config) CONFIG_PATH="${2:-}"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) log_error "unknown argument: $1"; usage; exit 1 ;;
  esac
done

# ---------------------------------------------------------------------------
preflight() {
  if [[ "$(id -u)" -ne 0 ]]; then
    log_error "run as root: sudo ./install.sh"
    exit 1
  fi
  if ! is_debian_13; then
    log_error "this bootstrap targets Debian 13 (trixie) only"
    if [[ -f /etc/os-release ]]; then
      # shellcheck disable=SC1091
      . /etc/os-release
      log_error "detected: ${PRETTY_NAME:-unknown}"
    fi
    exit 1
  fi
  if ! command_exists python3; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y --no-install-recommends python3
  fi
}

setup_logging() {
  export GAAB_LOG_DIR="${GAAB_LOG_DIR:-/var/log/gaab-homelab}"
  export GAAB_STATE_DIR="${GAAB_STATE_DIR:-/var/lib/gaab-homelab}"
  ensure_dir "$GAAB_LOG_DIR" 755
  ensure_dir "$GAAB_STATE_DIR" 755
  export GAAB_LOG_FILE="$GAAB_LOG_DIR/install-$(date +%Y%m%d-%H%M%S).log"
  ln -sfn "$GAAB_LOG_FILE" "$GAAB_LOG_DIR/install.log"
  touch "$GAAB_LOG_FILE"
  log_info "log → $GAAB_LOG_FILE"
}

load_and_apply_config() {
  if [[ -f "$ROOT/config/local.yaml" && "$CONFIG_PATH" == "$ROOT/config/default.yaml" ]]; then
    CONFIG_PATH="$ROOT/config/local.yaml"
    log_info "using local override: config/local.yaml"
  fi
  # Allow relative paths
  if [[ "$CONFIG_PATH" != /* ]]; then
    CONFIG_PATH="$ROOT/$CONFIG_PATH"
  fi
  load_config "$CONFIG_PATH"
  if [[ -n "$PROFILE_OVERRIDE" ]]; then
    export CFG_PROFILE="$PROFILE_OVERRIDE"
  fi
  apply_profile
  local tu
  tu="$(cfg user "")"
  if [[ -n "$tu" ]]; then
    export GAAB_TARGET_USER="$tu"
  else
    export GAAB_TARGET_USER="$(resolve_target_user)"
  fi
  if [[ -z "${GAAB_TARGET_USER:-}" ]]; then
    log_error "could not determine target user — set user: in YAML or run via sudo from that account"
    exit 1
  fi
  if ! getent passwd "$GAAB_TARGET_USER" >/dev/null; then
    log_error "target user does not exist: $GAAB_TARGET_USER"
    exit 1
  fi
  export GAAB_TARGET_HOME
  GAAB_TARGET_HOME="$(resolve_target_home)"
  log_info "target user=$GAAB_TARGET_USER home=$GAAB_TARGET_HOME profile=$(cfg profile)"
}

# Module table: id|script|condition_fn_or_true
MODULES=(
  "01-system|scripts/01-system.sh|true"
  "02-packages|scripts/02-packages.sh|true"
  "03-user|scripts/03-user.sh|true"
  "04-git|scripts/04-git.sh|want_git"
  "05-shell|scripts/05-shell.sh|true"
  "06-python|scripts/06-python.sh|want_python"
  "07-node|scripts/07-node.sh|want_node"
  "08-docker|scripts/08-docker.sh|want_docker"
  "09-ssh|scripts/09-ssh.sh|want_ssh"
  "10-firewall|scripts/10-firewall.sh|want_firewall"
  "11-directories|scripts/11-directories.sh|true"
  "12-hardware|scripts/12-hardware.sh|want_hardware"
  "13-hyprland|scripts/13-hyprland.sh|want_desktop"
  "14-panacea|scripts/14-panacea.sh|want_panacea"
  "15-ollama|scripts/15-ollama.sh|want_ollama"
  "99-report|scripts/99-report.sh|true"
)

want_git()      { cfg_bool development.git true; }
want_python()   { cfg_bool development.python true; }
want_node()     { cfg_bool development.node true; }
want_docker()   { cfg_bool development.docker true; }
want_ssh()      { cfg_bool ssh.enabled true; }
want_firewall() { cfg_bool firewall.enabled true; }
want_hardware() { cfg_bool hardware.detect true; }
want_desktop()  { cfg_bool desktop.enabled true; }
want_panacea()  {
  cfg_bool desktop.enabled true || return 1
  [[ "$(cfg desktop.rice panacea)" == "panacea" ]]
}
want_ollama()   { cfg_bool ai.ollama true; }

run_modules() {
  local entry id script cond
  local failed=0
  for entry in "${MODULES[@]}"; do
    IFS='|' read -r id script cond <<<"$entry"
    if [[ "$cond" != "true" ]]; then
      if ! "$cond"; then
        log_skip "module $id skipped by config/profile"
        report_set "$id" "SKIPPED"
        continue
      fi
    fi
    if [[ "$FORCE" != "1" ]] && module_done "$id" && [[ "$id" != "99-report" ]] && [[ "$id" != "12-hardware" ]]; then
      log_skip "module $id already done (use --force to redo)"
      continue
    fi
    if [[ "$DRY_RUN" == "1" ]]; then
      log_info "dry-run: would run $id ($script)"
      continue
    fi
    log_step "Module $id"
    # shellcheck disable=SC1090
    if ! bash -euo pipefail "$ROOT/$script"; then
      log_error "module $id FAILED — see $GAAB_LOG_FILE"
      report_set "$id" "FAILED"
      failed=1
      break
    fi
    if [[ "$id" != "99-report" ]]; then
      mark_module_done "$id"
      report_set "$id" "OK"
    fi
  done
  return "$failed"
}

main() {
  printf '\n%sGaab Homelab Bootstrap%s\n' $'\e[1m' $'\e[0m'
  printf 'repo: %s\n' "$ROOT"
  preflight
  setup_logging
  load_and_apply_config
  export ROOT GAAB_FORCE="$FORCE"
  run_modules
  local rc=$?
  if [[ "$DRY_RUN" == "1" ]]; then
    log_info "dry-run complete"
    exit 0
  fi
  if [[ $rc -ne 0 ]]; then
    log_error "installation aborted with errors"
    exit 1
  fi
  log_success "bootstrap finished"
}

main "$@"
