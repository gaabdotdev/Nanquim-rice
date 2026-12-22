#!/usr/bin/env bash
# 07 — Node.js via fnm (LTS configurable, no random global npm pkgs)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"
lts="$(cfg node.lts 22)"
FNM_DIR="$home/.local/share/fnm"

install_fnm() {
  if [[ -x "$FNM_DIR/fnm" ]] || run_as_user bash -lc 'command -v fnm' >/dev/null 2>&1; then
    log_skip "fnm already present"
    return 0
  fi
  apt_install unzip curl ca-certificates
  local arch
  arch="$(uname -m)"
  local asset
  case "$arch" in
    x86_64) asset="fnm-linux.zip" ;;
    aarch64|arm64) asset="fnm-arm64.zip" ;;
    *) log_error "unsupported arch for fnm: $arch"; return 1 ;;
  esac
  local tmp
  tmp="$(mktemp -d)"
  # Pin to a release asset name pattern from GitHub releases latest
  local url="https://github.com/Schniz/fnm/releases/latest/download/${asset}"
  log_success "downloading fnm ($asset)"
  curl -fsSL "$url" -o "$tmp/fnm.zip"
  unzip -q "$tmp/fnm.zip" -d "$tmp"
  ensure_dir "$home/.local/share" 755 "$u:$u"
  ensure_dir "$FNM_DIR" 755 "$u:$u"
  install -o "$u" -g "$u" -m 755 "$tmp/fnm" "$FNM_DIR/fnm"
  ensure_dir "$home/.local/bin" 755 "$u:$u"
  run_as_user ln -sfn "$FNM_DIR/fnm" "$home/.local/bin/fnm"
  rm -rf "$tmp"
  log_success "fnm installed to $FNM_DIR"
}

# Shell hook snippet (zsh + bash) — append once
install_shell_hook() {
  local snippet
  snippet=$(cat <<'EOF'
# >>> gaab-homelab fnm >>>
export PATH="$HOME/.local/share/fnm:$HOME/.local/bin:$PATH"
if command -v fnm >/dev/null 2>&1; then
  eval "$(fnm env --use-on-cd --shell bash)"
fi
# <<< gaab-homelab fnm <<<
EOF
)
  local rc
  for rc in "$home/.bashrc" "$home/.zshrc"; do
    touch "$rc"
    chown "$u:$u" "$rc"
    if grep -q 'gaab-homelab fnm' "$rc" 2>/dev/null; then
      log_skip "fnm hook already in $(basename "$rc")"
      continue
    fi
    # zsh variant
    if [[ "$(basename "$rc")" == ".zshrc" ]]; then
      snippet=${snippet//--shell bash/--shell zsh}
    fi
    printf '\n%s\n' "$snippet" >>"$rc"
    chown "$u:$u" "$rc"
    log_success "fnm hook → $(basename "$rc")"
  done
}

install_fnm
install_shell_hook

# Install LTS node
run_as_user bash -lc "
  export PATH=\"\$HOME/.local/share/fnm:\$HOME/.local/bin:\$PATH\"
  eval \"\$(fnm env --shell bash)\"
  fnm install $lts
  fnm default $lts
  node --version
  npm --version
"

if run_as_user bash -lc 'export PATH="$HOME/.local/bin:$HOME/.local/share/fnm:$PATH"; eval "$(fnm env --shell bash)"; command -v node' >/dev/null; then
  ver="$(run_as_user bash -lc 'export PATH="$HOME/.local/bin:$HOME/.local/share/fnm:$PATH"; eval "$(fnm env --shell bash)"; node --version')"
  report_set node "READY"
  log_success "node $ver (fnm, LTS $lts)"
else
  report_set node "FAILED"
  exit 1
fi
