#!/usr/bin/env bash
# Apply never-sleep + PT-BR keyboard (sourced from 01-system or run alone).
# shellcheck shell=bash

gaab_configure_power_never_sleep() {
  if ! cfg_bool power.never_sleep true; then
    log_skip "power.never_sleep disabled"
    return 0
  fi

  ensure_dir /etc/systemd/logind.conf.d 755
  local src="$ROOT/configs/systemd/logind-gaab-homelab.conf"
  local dst="/etc/systemd/logind.conf.d/99-gaab-homelab.conf"
  if [[ -f "$src" ]]; then
    if [[ -f "$dst" ]] && cmp -s "$src" "$dst"; then
      log_skip "logind never-sleep already applied"
    else
      [[ -f "$dst" ]] && backup_file "$dst" >/dev/null || true
      install -m 644 "$src" "$dst"
      log_success "logind: ignore lid/suspend/hibernate (power button still powers off)"
    fi
  fi

  # Mask sleep targets so nothing can enter suspend/hibernate via systemd
  local t
  for t in sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target; do
    if systemctl is-enabled "$t" 2>/dev/null | grep -q masked; then
      log_skip "masked $t"
    else
      systemctl mask "$t" >/dev/null 2>&1 || true
      log_success "masked $t"
    fi
  done

  # Belt-and-suspenders: persistent inhibit (blocks idle:sleep)
  local unit=/etc/systemd/system/gaab-never-sleep.service
  local content
  content=$(cat <<'EOF'
[Unit]
Description=Gaab Homelab — block idle sleep/suspend (homelab always-on)
Documentation=file:///opt/gaab/docs
After=multi-user.target

[Service]
Type=simple
ExecStart=/usr/bin/systemd-inhibit --what=idle:sleep:handle-lid-switch --who=gaab-homelab --why="Homelab must stay online" --mode=block /usr/bin/sleep infinity
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
)
  if [[ -f "$unit" ]] && [[ "$(cat "$unit")" == "$content" ]]; then
    log_skip "gaab-never-sleep.service already installed"
  else
    [[ -f "$unit" ]] && backup_file "$unit" >/dev/null || true
    printf '%s\n' "$content" >"$unit"
    systemctl daemon-reload
    log_success "installed gaab-never-sleep.service"
  fi
  systemctl enable --now gaab-never-sleep.service >/dev/null 2>&1 || true

  # Do not let hypridle blank/suspend if present
  systemctl --global disable hypridle.service 2>/dev/null || true
  systemctl --user disable --now hypridle.service 2>/dev/null || true

  # GNOME power (if gsettings available for target user) — ignore idle sleep
  if command_exists sudo && [[ -n "${GAAB_TARGET_USER:-}" ]]; then
    sudo -u "$GAAB_TARGET_USER" dbus-run-session gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing' 2>/dev/null || true
    sudo -u "$GAAB_TARGET_USER" dbus-run-session gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-battery-type 'nothing' 2>/dev/null || true
    sudo -u "$GAAB_TARGET_USER" dbus-run-session gsettings set org.gnome.desktop.session idle-delay 0 2>/dev/null || true
  fi

  systemctl restart systemd-logind.service 2>/dev/null || true
  report_set power "NEVER_SLEEP"
  log_success "power policy: never sleep/suspend/hibernate (physical power button OK)"
}

gaab_configure_keyboard_ptbr() {
  local layout variant model
  layout="$(cfg keyboard.layout br)"
  variant="$(cfg keyboard.variant abnt2)"
  model="$(cfg keyboard.model pc105)"

  if ! cfg_bool keyboard.apply true; then
    log_skip "keyboard.apply disabled"
    return 0
  fi

  apt_install console-setup keyboard-configuration 2>/dev/null || true

  local kb=/etc/default/keyboard
  local content
  content=$(cat <<EOF
# Managed by gaab-homelab
XKBMODEL="${model}"
XKBLAYOUT="${layout}"
XKBVARIANT="${variant}"
XKBOPTIONS=""
BACKSPACE="guess"
EOF
)
  if [[ -f "$kb" ]] && [[ "$(cat "$kb")" == "$content" ]]; then
    log_skip "keyboard already ${layout}/${variant}"
  else
    backup_file "$kb" >/dev/null || true
    printf '%s\n' "$content" >"$kb"
    log_success "wrote /etc/default/keyboard (${layout} ${variant})"
  fi

  # Apply now (console + X11 defaults for greeters)
  if command_exists localectl; then
    localectl set-keymap "${layout}" 2>/dev/null \
      || localectl set-keymap br-abnt2 2>/dev/null \
      || true
    localectl set-x11-keymap "$layout" "$model" "$variant" "" 2>/dev/null || true
  fi
  if command_exists setupcon; then
    setupcon --force >/dev/null 2>&1 || true
  fi

  report_set keyboard "${layout}-${variant}"
  log_success "keyboard → PT-BR (${layout}/${variant})"
}
