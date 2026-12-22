#!/usr/bin/env bash
# Shared helpers for gaab-homelab bootstrap.
# shellcheck disable=SC2034

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
_log_ts() { date '+%Y-%m-%d %H:%M:%S'; }

_log_write() {
  local level="$1"; shift
  local msg="$*"
  local line="[$(_log_ts)] [$level] $msg"
  printf '%s\n' "$line" >&2
  if [[ -n "${GAAB_LOG_FILE:-}" ]]; then
    printf '%s\n' "$line" >>"$GAAB_LOG_FILE" 2>/dev/null || true
  fi
}

log_info()    { _log_write "INFO"  "$*"; }
log_success() { _log_write "OK"    "$*"; printf '  [+] %s\n' "$*"; }
log_skip()    { _log_write "SKIP"  "$*"; printf '  [=] %s\n' "$*"; }
log_warning() { _log_write "WARN"  "$*"; printf '  [!] %s\n' "$*" >&2; }
log_error()   { _log_write "ERROR" "$*"; printf '  [x] %s\n' "$*" >&2; }
log_step()    { _log_write "STEP"  "$*"; printf '\n==> %s\n' "$*"; }

# ---------------------------------------------------------------------------
# Predicates
# ---------------------------------------------------------------------------
command_exists() { command -v "$1" >/dev/null 2>&1; }

package_installed() {
  dpkg -s "$1" 2>/dev/null | grep -q '^Status: install ok installed'
}

service_active() {
  systemctl is-active --quiet "$1" 2>/dev/null
}

service_enabled() {
  systemctl is-enabled --quiet "$1" 2>/dev/null
}

is_debian_13() {
  [[ -f /etc/os-release ]] || return 1
  # shellcheck disable=SC1091
  . /etc/os-release
  [[ "${ID:-}" == "debian" && "${VERSION_ID:-}" == "13" ]]
}

# ---------------------------------------------------------------------------
# Files / backups
# ---------------------------------------------------------------------------
backup_file() {
  local f="$1"
  [[ -e "$f" ]] || return 0
  local bak="${f}.gaab-bak.$(date +%Y%m%d-%H%M%S)"
  cp -a "$f" "$bak"
  log_info "backup: $f → $bak"
  printf '%s\n' "$bak"
}

ensure_dir() {
  local d="$1" mode="${2:-755}" owner="${3:-}"
  if [[ -d "$d" ]]; then
    return 0
  fi
  mkdir -p "$d"
  chmod "$mode" "$d"
  if [[ -n "$owner" ]]; then
    chown "$owner" "$d"
  fi
  return 0
}

# Write file only if content differs. Backs up existing file first.
write_file_if_changed() {
  local dest="$1"
  local content="$2"
  local owner="${3:-}"
  local mode="${4:-644}"

  if [[ -f "$dest" ]] && [[ "$(cat "$dest")" == "$content" ]]; then
    return 1  # unchanged
  fi
  ensure_dir "$(dirname "$dest")"
  if [[ -f "$dest" ]]; then
    backup_file "$dest" >/dev/null
  fi
  printf '%s\n' "$content" >"$dest"
  chmod "$mode" "$dest"
  if [[ -n "$owner" ]]; then
    chown "$owner" "$dest"
  fi
  return 0
}

# ---------------------------------------------------------------------------
# Apt helpers (idempotent)
# ---------------------------------------------------------------------------
apt_update_once() {
  if [[ "${GAAB_APT_UPDATED:-0}" == "1" ]]; then
    return 0
  fi
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  GAAB_APT_UPDATED=1
}

apt_install() {
  export DEBIAN_FRONTEND=noninteractive
  local pkgs=("$@")
  local missing=()
  local p
  for p in "${pkgs[@]}"; do
    if package_installed "$p"; then
      continue
    fi
    missing+=("$p")
  done
  if [[ ${#missing[@]} -eq 0 ]]; then
    return 0
  fi
  apt_update_once
  apt-get install -y --no-install-recommends "${missing[@]}"
}

apt_install_backports() {
  export DEBIAN_FRONTEND=noninteractive
  local pkgs=("$@")
  apt_update_once
  apt-get install -y --no-install-recommends -t trixie-backports "${pkgs[@]}" \
    || apt-get install -y --no-install-recommends "${pkgs[@]}"
}

# ---------------------------------------------------------------------------
# State (idempotency markers)
# ---------------------------------------------------------------------------
state_dir() {
  printf '%s\n' "${GAAB_STATE_DIR:-/var/lib/gaab-homelab}"
}

state_get() {
  local key="$1"
  local f
  f="$(state_dir)/${key}"
  [[ -f "$f" ]] && cat "$f" || true
}

state_set() {
  local key="$1" val="${2:-1}"
  ensure_dir "$(state_dir)" 755
  printf '%s\n' "$val" >"$(state_dir)/${key}"
}

module_done() {
  local name="$1"
  [[ "$(state_get "module.${name}")" == "done" ]]
}

mark_module_done() {
  local name="$1"
  state_set "module.${name}" "done"
}

# ---------------------------------------------------------------------------
# Target user (never hardcode /home/gaab)
# ---------------------------------------------------------------------------
# When run via sudo, prefer the invoking user.
resolve_target_user() {
  if [[ -n "${GAAB_TARGET_USER:-}" ]]; then
    printf '%s\n' "$GAAB_TARGET_USER"
    return
  fi
  if [[ -n "${SUDO_USER:-}" && "${SUDO_USER}" != "root" ]]; then
    printf '%s\n' "$SUDO_USER"
    return
  fi
  if [[ "$(id -u)" -ne 0 ]]; then
    id -un
    return
  fi
  # root without SUDO_USER — fall back to config or refuse later
  printf '%s\n' "${CONFIG_USER:-}"
}

resolve_target_home() {
  local u
  u="$(resolve_target_user)"
  if [[ -z "$u" ]]; then
    log_error "cannot resolve target user"
    return 1
  fi
  getent passwd "$u" | cut -d: -f6
}

run_as_user() {
  local u
  u="$(resolve_target_user)"
  if [[ "$(id -u)" -eq 0 && "$u" != "root" ]]; then
    sudo -u "$u" -H "$@"
  else
    "$@"
  fi
}

# ---------------------------------------------------------------------------
# Config accessors (populated by lib/config.sh)
# ---------------------------------------------------------------------------
cfg() {
  # cfg path.to.key [default]
  local key="$1" default="${2:-}"
  local var val
  var="$(printf 'CFG_%s' "$key" | tr 'a-z.-' 'A-Z__')"
  # portable indirect read (bash)
  eval "val=\"\${${var}-__UNSET__}\""
  if [[ "$val" == "__UNSET__" ]]; then
    printf '%s\n' "$default"
  else
    printf '%s\n' "$val"
  fi
}

cfg_bool() {
  local v
  v="$(cfg "$1" "${2:-false}")"
  v="$(printf '%s' "$v" | tr '[:upper:]' '[:lower:]')"
  case "$v" in
    1|true|yes|on) return 0 ;;
    *) return 1 ;;
  esac
}

# ---------------------------------------------------------------------------
# Report status helpers (written by modules, read by 99-report)
# ---------------------------------------------------------------------------
report_set() {
  local key="$1" val="$2"
  ensure_dir "$(state_dir)/report" 755
  printf '%s\n' "$val" >"$(state_dir)/report/${key}"
}

report_get() {
  local key="$1" default="${2:-UNKNOWN}"
  local f
  f="$(state_dir)/report/${key}"
  if [[ -f "$f" ]]; then
    cat "$f"
  else
    printf '%s\n' "$default"
  fi
}
