#!/usr/bin/env bash
# 03 — user groups & sudo
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"
log_info "configuring user $u"

# Ensure sudo group membership
if getent group sudo >/dev/null; then
  if id -nG "$u" | grep -qw sudo; then
    log_skip "$u already in sudo"
  else
    usermod -aG sudo "$u"
    log_success "added $u to sudo"
  fi
fi

# Common useful groups (create if missing)
for g in adm systemd-journal; do
  getent group "$g" >/dev/null || continue
  if id -nG "$u" | grep -qw "$g"; then
    log_skip "$u already in $g"
  else
    usermod -aG "$g" "$u" || true
    log_success "added $u to $g"
  fi
done

# Passwordless sudo is NOT enabled by default (security).
# Optional drop-in only if file already managed by us.
SUDOERS_D="/etc/sudoers.d/gaab-homelab"
if [[ ! -f "$SUDOERS_D" ]]; then
  log_skip "leaving sudo password prompt intact (no passwordless sudo)"
fi

report_set user "READY"
log_success "user configured"
