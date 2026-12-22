#!/usr/bin/env bash
# 11 — directory layout (~/dev, ~/lab, /srv, /opt/gaab)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"

mkuserdir() {
  local d="$1"
  if [[ -d "$d" ]]; then
    log_skip "exists $d"
  else
    ensure_dir "$d" 755 "$u:$u"
    log_success "created $d"
  fi
}

if cfg_bool directories.create_home_layout true; then
  mkuserdir "$home/dev"
  mkuserdir "$home/dev/projects"
  mkuserdir "$home/dev/experiments"
  mkuserdir "$home/dev/archive"
  mkuserdir "$home/lab"
  mkuserdir "$home/lab/scripts"
  mkuserdir "$home/lab/configs"
  mkuserdir "$home/lab/notes"
  mkuserdir "$home/downloads"
fi

if cfg_bool directories.create_srv_layout true; then
  for d in /srv/apps /srv/docker /srv/docker/compose /srv/docker/volumes /srv/docker/data \
           /srv/backups /srv/services; do
    if [[ -d "$d" ]]; then
      log_skip "exists $d"
    else
      ensure_dir "$d" 755
      log_success "created $d"
    fi
  done
  # Allow target user to manage compose trees
  chown -R "$u:$u" /srv/docker/compose 2>/dev/null || true
  # README markers
  if [[ ! -f /srv/docker/README.md ]]; then
    cat >/srv/docker/README.md <<'EOF'
# /srv/docker

Place compose projects under `compose/<name>/`.
Prefer binding published ports to `127.0.0.1` — see `/opt/gaab/docs/firewall-docker.md`.
EOF
  fi
fi

if cfg_bool directories.create_opt_gaab true; then
  ensure_dir /opt/gaab 755
  ensure_dir /opt/gaab/bin 755
  ensure_dir /opt/gaab/docs 755
  ensure_dir /opt/gaab/state 755
  # Homelab console hooks placeholder (Panacea future)
  ensure_dir /opt/gaab/homelab-console 755
  ensure_dir /opt/gaab/homelab-console/hooks 755
  if [[ ! -f /opt/gaab/homelab-console/README.md ]]; then
    cat >/opt/gaab/homelab-console/README.md <<'EOF'
# Homelab console (future)

Reserved for Panacea navbar integration:

SYS · NET · STORAGE · DOCKER · AI · APPS · LOGS · TERM

v1 only prepares this directory — no dashboard UI yet.
EOF
  fi
  log_success "/opt/gaab ready"
fi

# Optional XDG media dir removal — OFF by default
if cfg_bool directories.remove_xdg_media_dirs false; then
  log_warning "remove_xdg_media_dirs=true is enabled — skipping destructive deletes in v1 for safety"
fi

report_set directories "READY"
[[ -d /srv/docker ]] && report_set srv "OK" || report_set srv "MISSING"
[[ -d "$home/dev" ]] && report_set home_dev "OK" || report_set home_dev "MISSING"
log_success "directories ready"
