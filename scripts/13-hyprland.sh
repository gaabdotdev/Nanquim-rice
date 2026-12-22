#!/usr/bin/env bash
# 13 — Hyprland as optional local admin GUI (services must not depend on it)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"

log_info "Hyprland is optional desktop — Docker/SSH/Ollama remain independent"

# Core compositor stack from backports when available
PKGS=(
  hyprland xdg-desktop-portal-hyprland xwayland
  hyprpaper
  foot
  wl-clipboard grim slurp
  fonts-noto-core fonts-noto-color-emoji
)
# hypridle intentionally omitted — homelab never sleeps (see power.never_sleep)
apt_install_backports "${PKGS[@]}" || apt_install "${PKGS[@]}"

# If hypridle got pulled as a dependency, disable it
systemctl --global disable hypridle.service 2>/dev/null || true
rm -f /etc/systemd/user/graphical-session.target.wants/hypridle.service 2>/dev/null || true

# Seat / video groups
for g in video render input; do
  getent group "$g" >/dev/null || continue
  if id -nG "$u" | grep -qw "$g"; then
    log_skip "$u in $g"
  else
    usermod -aG "$g" "$u" || true
    log_success "added $u to $g"
  fi
done

# Minimal session wrapper — does not replace Panacea; Panacea module overlays rice
ensure_dir "$home/.config/hypr" 755 "$u:$u"
WRAP="$home/.config/hypr/gaab-start-hyprland.sh"
if [[ ! -f "$WRAP" ]]; then
  cat >"$WRAP" <<'EOF'
#!/usr/bin/env bash
# Started from TTY or display manager — services do not depend on this session.
export XDG_SESSION_TYPE=wayland
export XDG_CURRENT_DESKTOP=Hyprland
exec Hyprland
EOF
  chown "$u:$u" "$WRAP"
  chmod 755 "$WRAP"
  log_success "wrote $WRAP"
else
  log_skip "start wrapper exists"
fi

# Desktop entry for GDM/SDDM if present (optional)
DM="$(cfg desktop.display_manager none)"
if [[ "$DM" != "none" ]]; then
  log_info "display_manager=$DM requested — ensure package installed separately if needed"
fi

# Versioned stub config only if no hyprland config at all
if [[ ! -f "$home/.config/hypr/hyprland.conf" && ! -f "$home/.config/hypr/hyprland.lua" ]]; then
  if [[ -f "$ROOT/configs/hypr/hyprland.conf.stub" ]]; then
    install -o "$u" -g "$u" -m 644 "$ROOT/configs/hypr/hyprland.conf.stub" \
      "$home/.config/hypr/hyprland.conf"
    log_success "installed minimal hyprland.conf stub (Panacea will replace)"
  fi
else
  log_skip "hypr config already present — not overwritten"
fi

if command_exists Hyprland || command_exists hyprland; then
  report_set hyprland "READY"
  log_success "Hyprland packages installed"
else
  report_set hyprland "FAILED"
  exit 1
fi
