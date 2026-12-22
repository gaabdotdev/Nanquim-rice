#!/usr/bin/env bash
# 02 — base + admin + network packages
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

BASE=(
  curl wget git ca-certificates gnupg unzip zip rsync jq tree file less man-db
  build-essential
)
ADMIN=(
  btop htop ncdu iotop lsof strace psmisc procps pciutils usbutils
  smartmontools lm-sensors nvme-cli ethtool
)
NET=(
  iproute2 iputils-ping dnsutils net-tools traceroute openssh-client
)

log_success "installing base packages"
apt_install "${BASE[@]}"
log_success "installing admin packages"
apt_install "${ADMIN[@]}"
log_success "installing network packages"
apt_install "${NET[@]}"

# sensors detect is best-effort
sensors-detect --auto >/dev/null 2>&1 || true

report_set packages "READY"
log_success "packages ready"
