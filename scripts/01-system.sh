#!/usr/bin/env bash
# 01 — system base: apt, timezone, locale, hostname, chrony
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null
apply_profile

export DEBIAN_FRONTEND=noninteractive

# Backports (Hyprland stack lives here on Debian 13)
if cfg_bool system.enable_backports true; then
  if ! grep -Rqs 'trixie-backports' /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null; then
    log_success "enabling trixie-backports"
    printf 'deb http://deb.debian.org/debian trixie-backports main contrib non-free-firmware\n' \
      >/etc/apt/sources.list.d/trixie-backports.list
  else
    log_skip "trixie-backports already present"
  fi
fi

apt_update_once

if cfg_bool system.apt_upgrade true; then
  log_success "apt upgrade"
  apt-get upgrade -y
else
  log_skip "apt upgrade disabled"
fi

# Essential early packages
apt_install ca-certificates curl wget gnupg sudo locales systemd-timesyncd

# Hostname
hn="$(cfg hostname gaab-server)"
cur="$(hostnamectl --static 2>/dev/null || hostname)"
if [[ "$cur" != "$hn" ]]; then
  hostnamectl set-hostname "$hn"
  if grep -qE '^10\.0\.0\.1|^127\.0\.1\.1' /etc/hosts 2>/dev/null; then
    sed -i -E "s/^(10\\.0\\.0\\.1|127\\.0\\.1\\.1)[[:space:]].*/\\1\t${hn}/" /etc/hosts || true
  elif ! grep -qw "$hn" /etc/hosts; then
    printf '127.0.1.1\t%s\n' "$hn" >>/etc/hosts
  fi
  log_success "hostname → $hn"
else
  log_skip "hostname already $hn"
fi

# Timezone
tz="$(cfg timezone America/Sao_Paulo)"
if [[ -f "/usr/share/zoneinfo/$tz" ]]; then
  if [[ "$(timedatectl show -p Timezone --value 2>/dev/null || true)" != "$tz" ]]; then
    timedatectl set-timezone "$tz"
    log_success "timezone → $tz"
  else
    log_skip "timezone already $tz"
  fi
else
  log_warning "timezone not found: $tz"
fi

# NTP
timedatectl set-ntp true 2>/dev/null || true
systemctl enable --now systemd-timesyncd.service 2>/dev/null || true
log_skip "time sync via systemd-timesyncd"

# Locale
loc="$(cfg locale en_US.UTF-8)"
loc_time="$(cfg locale_time en_GB.UTF-8)"
if [[ -f /etc/locale.gen ]]; then
  for L in "$loc" "$loc_time"; do
    if ! locale -a 2>/dev/null | grep -qiE "^${L%%.*}"; then
      sed -i "s/^#\s*${L} UTF-8/${L} UTF-8/" /etc/locale.gen || true
      grep -q "^${L} UTF-8" /etc/locale.gen || echo "${L} UTF-8" >>/etc/locale.gen
    fi
  done
  locale-gen >/dev/null
fi
if [[ ! -f /etc/default/locale ]] || ! grep -q "LANG=$loc" /etc/default/locale 2>/dev/null; then
  backup_file /etc/default/locale >/dev/null || true
  cat >/etc/default/locale <<EOF
LANG=$loc
LC_TIME=$loc_time
EOF
  log_success "locale → LANG=$loc LC_TIME=$loc_time"
else
  log_skip "locale already configured"
fi

report_set system "READY"
log_success "system base configured"

# Never sleep + PT-BR keyboard (homelab always-on)
# shellcheck source=lib/power-keyboard.sh
source "$ROOT/lib/power-keyboard.sh"
gaab_configure_power_never_sleep
gaab_configure_keyboard_ptbr
