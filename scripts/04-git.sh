#!/usr/bin/env bash
# 04 — git
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

apt_install git
u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"

# Safe global defaults (system-wide)
git config --system init.defaultBranch "$(cfg git.default_branch main)" 2>/dev/null \
  || git config --global init.defaultBranch "$(cfg git.default_branch main)"

# Pull rebase as a safer default for shared repos — system if possible
git config --system pull.rebase false 2>/dev/null || true

name="$(cfg git.user_name "")"
email="$(cfg git.user_email "")"

as_user_git() {
  run_as_user git config --global "$@"
}

if [[ -n "$name" ]]; then
  cur="$(run_as_user git config --global user.name 2>/dev/null || true)"
  if [[ "$cur" != "$name" ]]; then
    as_user_git user.name "$name"
    log_success "git user.name → $name"
  else
    log_skip "git user.name already set"
  fi
else
  log_skip "git user.name not set in config (won't invent)"
fi

if [[ -n "$email" ]]; then
  cur="$(run_as_user git config --global user.email 2>/dev/null || true)"
  if [[ "$cur" != "$email" ]]; then
    as_user_git user.email "$email"
    log_success "git user.email → $email"
  else
    log_skip "git user.email already set"
  fi
else
  log_skip "git user.email not set in config (won't invent)"
fi

# Ensure ~/.gitconfig owned by user
if [[ -f "$home/.gitconfig" ]]; then
  chown "$u:$u" "$home/.gitconfig" || true
fi

if command_exists git; then
  report_set git "READY"
  log_success "git $(git --version | awk '{print $3}')"
else
  report_set git "FAILED"
  exit 1
fi
