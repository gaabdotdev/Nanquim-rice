#!/usr/bin/env bash
# 05 — shell tools (zsh + modern CLI); optional login shell change
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"

TOOLS=(zsh tmux fzf ripgrep fd-find bat eza neovim)
apt_install "${TOOLS[@]}"

# Debian: bat → batcat, fd → fdfind
ensure_dir "$home/.local/bin" 755 "$u:$u"
if command_exists batcat && ! command_exists bat; then
  run_as_user ln -sfn "$(command -v batcat)" "$home/.local/bin/bat"
  log_success "bat → batcat symlink"
fi
if command_exists fdfind && ! command_exists fd; then
  run_as_user ln -sfn "$(command -v fdfind)" "$home/.local/bin/fd"
  log_success "fd → fdfind symlink"
fi

# Minimal zshrc (only if missing)
ZSHRC_SRC="$ROOT/configs/shell/zshrc"
ZSHRC_DST="$home/.zshrc"
if [[ -f "$ZSHRC_SRC" ]]; then
  if [[ ! -f "$ZSHRC_DST" ]]; then
    install -o "$u" -g "$u" -m 644 "$ZSHRC_SRC" "$ZSHRC_DST"
    log_success "installed ~/.zshrc"
  else
    log_skip "~/.zshrc already exists (not overwritten)"
  fi
fi

# tmux.conf
TMUX_SRC="$ROOT/configs/shell/tmux.conf"
TMUX_DST="$home/.tmux.conf"
if [[ -f "$TMUX_SRC" && ! -f "$TMUX_DST" ]]; then
  install -o "$u" -g "$u" -m 644 "$TMUX_SRC" "$TMUX_DST"
  log_success "installed ~/.tmux.conf"
fi

if cfg_bool shell.set_as_login_shell false; then
  want="$(cfg shell.default zsh)"
  shell_path="$(command -v "$want" || true)"
  if [[ -n "$shell_path" ]]; then
    current="$(getent passwd "$u" | cut -d: -f7)"
    if [[ "$current" != "$shell_path" ]]; then
      backup_file /etc/passwd >/dev/null || true
      chsh -s "$shell_path" "$u"
      log_success "login shell → $shell_path (next login)"
    else
      log_skip "login shell already $shell_path"
    fi
  else
    log_warning "shell binary not found: $want"
  fi
else
  log_skip "login shell unchanged (shell.set_as_login_shell=false)"
fi

report_set shell "READY"
log_success "shell tools ready"
