#!/usr/bin/env bash
# 14 — Panacea rice (reproducible install + homelab console hooks stubs)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"
repo="$(cfg panacea.repo https://github.com/EnsixD/Panacea.git)"
ref="$(cfg panacea.ref main)"
clone_rel="$(cfg panacea.clone_dirname src/Panacea)"
flags="$(cfg panacea.install_flags '--no-grub --no-sddm --no-wallpapers --no-restart')"
clone_path="$home/$clone_rel"

apt_install git rsync

ensure_dir "$(dirname "$clone_path")" 755 "$u:$u"

if [[ -d "$clone_path/.git" ]]; then
  log_skip "Panacea clone exists — fetching $ref"
  run_as_user git -C "$clone_path" fetch --depth 1 origin "$ref" || true
  run_as_user git -C "$clone_path" checkout "$ref" || true
  run_as_user git -C "$clone_path" pull --ff-only origin "$ref" || true
else
  log_success "cloning Panacea → $clone_path"
  run_as_user git clone --depth 1 --branch "$ref" "$repo" "$clone_path"
fi

# Version pin record
sha="$(run_as_user git -C "$clone_path" rev-parse HEAD 2>/dev/null || echo unknown)"
state_set panacea.sha "$sha"
ensure_dir /opt/gaab/state 755
printf '%s\n' "$sha" >/opt/gaab/state/panacea.sha

# Homelab hooks (architecture only — no dashboard UI in v1)
if cfg_bool panacea.prepare_homelab_hooks true; then
  hooks=/opt/gaab/homelab-console/hooks
  ensure_dir "$hooks" 755
  for name in SYS NET STORAGE DOCKER AI APPS LOGS TERM; do
    f="$hooks/${name}.md"
    if [[ ! -f "$f" ]]; then
      cat >"$f" <<EOF
# $name

Placeholder for future Panacea navbar → homelab console integration.
EOF
    fi
  done
  # Link from versioned configs
  if [[ -d "$ROOT/configs/panacea/homelab-hooks" ]]; then
    rsync -a "$ROOT/configs/panacea/homelab-hooks/" "$hooks/" || true
  fi
  log_success "homelab console hooks prepared under /opt/gaab/homelab-console"
fi

# Run upstream installer as target user where possible; parts need root.
# Use yes-pipe carefully: only non-destructive flags from config.
if [[ -x "$clone_path/install.sh" ]]; then
  log_success "running Panacea install.sh $flags"
  # Root for deps/services; installer detects SUDO_USER
  # shellcheck disable=SC2086
  (
    cd "$clone_path"
    # Provide answers: continue=y, drivers=n, fish=n, reboot=n
    printf 'y\nn\nn\nn\n' | ./install.sh $flags || {
      log_warning "Panacea install returned non-zero — check logs; configs may still be partial"
    }
  )
else
  log_error "Panacea install.sh missing in clone"
  report_set panacea "FAILED"
  exit 1
fi

# ---------------------------------------------------------------------------
# Personal rice overlay — exact configs used by this repository.
# The upstream installer lays down defaults; the versioned configs below are
# the source of truth for the rice (lock screen, lyrics, Hyprland, kitty).
# ---------------------------------------------------------------------------
if [[ -d "$ROOT/configs/panacea" ]]; then
  rsync -a --exclude='homelab-hooks/' "$ROOT/configs/panacea/" "$home/.config/panacea/"
  log_success "overlaid Panacea configs from repo"
fi

if [[ -d "$ROOT/configs/hypr" ]]; then
  rsync -a --exclude='hyprland.conf.stub' "$ROOT/configs/hypr/" "$home/.config/hypr/"
  log_success "overlaid Hyprland configs from repo"
fi

if [[ -d "$ROOT/configs/kitty/active" ]]; then
  ensure_dir "$home/.config/kitty" 755 "$u:$u"
  rsync -a --exclude='rice/' "$ROOT/configs/kitty/active/" "$home/.config/kitty/"
  log_success "overlaid kitty configs from repo"
fi

# Single source for ~/.config/kitty/rice: the terminal module.
if [[ -d "$ROOT/configs/rice/modules/terminal/kitty" ]]; then
  kitty_src="$ROOT/configs/rice/modules/terminal/kitty"
  kitty_dst="$home/.config/kitty/rice"
  ensure_dir "$kitty_dst" 755 "$u:$u"
  rsync -a --delete "$kitty_src/rice/" "$kitty_dst/"
  rsync -a --delete "$kitty_src/deep-atlantic/" "$kitty_dst/deep-atlantic/"
  rsync -a --delete "$kitty_src/sessions/" "$kitty_dst/sessions/"
  rsync -a --delete "$kitty_src/profiles/" "$kitty_dst/profiles/"
  rsync -a "$kitty_src/quick-access-terminal.conf" "$kitty_dst/quick-access-terminal.conf"
  log_success "installed kitty/rice from terminal module source"
fi

# Repo configs are snapshots from /home/gaab; rewrite owner path for new users.
for cfgdir in "$home/.config/hypr" "$home/.config/panacea"; do
  [[ -d "$cfgdir" ]] || continue
  find "$cfgdir" -type f \( -name '*.lua' -o -name '*.conf' -o -name '*.sh' -o -name '*.py' \) -print0 \
    | xargs -0 -r grep -Il '/home/gaab' 2>/dev/null \
    | xargs -r sed -i "s|/home/gaab|$home|g" || true
done

# Bundled RICE source (lyrics / Spotify config) so the rice is self-contained.
if [[ -d "$ROOT/configs/rice" ]]; then
  RICE_DEST="$home/.local/share/gaab-homelab/rice"
  ensure_dir "$RICE_DEST" 755 "$u:$u"
  rsync -a "$ROOT/configs/rice/" "$RICE_DEST/"
  ensure_dir "$home/.config/rice" 755 "$u:$u"
  ln -sfn "$RICE_DEST/modules/media/config/media.yaml" "$home/.config/rice/media.yaml"
  ln -sfn "$RICE_DEST/modules/screenshots/config/screenshots.yaml" "$home/.config/rice/screenshots.yaml"
  if [[ -f "$ROOT/configs/rice-overlay/media.local.yaml" ]]; then
    install -o "$u" -g "$u" -m 644 "$ROOT/configs/rice-overlay/media.local.yaml" \
      "$home/.config/rice/media.local.yaml"
  fi
  log_success "installed bundled RICE source and media config"
fi

chown -R "$u:$u" "$home/.config/panacea" "$home/.config/hypr" "$home/.config/kitty" "$home/.config/rice" 2>/dev/null || true
[[ -d "$home/.local/share/gaab-homelab/rice" ]] && chown -R "$u:$u" "$home/.local/share/gaab-homelab/rice" || true

# Marker for future console
ensure_dir "$home/.config/panacea" 755 "$u:$u"
MARKER="$home/.config/panacea/gaab-homelab.json"
cat >"$MARKER" <<EOF
{
  "homelab_console": true,
  "hooks_dir": "/opt/gaab/homelab-console/hooks",
  "bootstrap_sha": "$sha",
  "navbar_future": ["SYS","NET","STORAGE","DOCKER","AI","APPS","LOGS","TERM"],
  "keyboard": "br-abnt2",
  "power": "never_sleep"
}
EOF
chown "$u:$u" "$MARKER"

# Force PT-BR ABNT2 on Panacea Hyprland input (upstream may ship us,ru)
layout="$(cfg keyboard.layout br)"
variant="$(cfg keyboard.variant abnt2)"
INPUT_LUA="$home/.config/hypr/lua/input.lua"
INPUT_CONF="$home/.config/hypr/custom/general.conf"
if cfg_bool keyboard.apply true; then
  if [[ -f "$INPUT_LUA" ]]; then
    backup_file "$INPUT_LUA" >/dev/null || true
    # Replace kb_layout / kb_variant lines idempotently
    sed -i -E "s/kb_layout\\s*=\\s*\"[^\"]*\"/kb_layout  = \"${layout}\"/" "$INPUT_LUA"
    sed -i -E "s/kb_variant\\s*=\\s*\"[^\"]*\"/kb_variant = \"${variant}\"/" "$INPUT_LUA"
    chown "$u:$u" "$INPUT_LUA"
    log_success "Panacea input.lua → ${layout}/${variant}"
  fi
  # Also drop a custom conf fragment if Lua path missing
  ensure_dir "$home/.config/hypr/custom" 755 "$u:$u"
  FRAG="$home/.config/hypr/custom/gaab-keyboard.conf"
  cat >"$FRAG" <<EOF
# Managed by gaab-homelab
input {
    kb_layout = ${layout}
    kb_variant = ${variant}
    kb_model = $(cfg keyboard.model pc105)
}
EOF
  chown "$u:$u" "$FRAG"
  # Ensure sourced from fallback conf if present
  if [[ -f "$home/.config/hypr/hyprland.conf" ]] && ! grep -q 'gaab-keyboard.conf' "$home/.config/hypr/hyprland.conf"; then
    echo "source = ~/.config/hypr/custom/gaab-keyboard.conf" >>"$home/.config/hypr/hyprland.conf"
  fi
fi

# Re-assert never-sleep after desktop packages (hypridle, etc.)
# shellcheck source=lib/power-keyboard.sh
source "$ROOT/lib/power-keyboard.sh"
gaab_configure_power_never_sleep

if [[ -f "$home/.config/panacea/shell.qml" ]] || command_exists qs; then
  report_set panacea "READY"
  log_success "Panacea configured (sha ${sha:0:7})"
else
  report_set panacea "DEGRADED"
  log_warning "Panacea files incomplete — rerun with --force after fixing deps"
fi
