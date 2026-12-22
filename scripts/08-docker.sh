#!/usr/bin/env bash
# 08 — Docker Engine + Compose plugin (official Docker apt repo)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

u="${GAAB_TARGET_USER:?}"

if command_exists docker && docker compose version >/dev/null 2>&1; then
  log_skip "docker + compose already installed"
else
  apt_install ca-certificates curl gnupg
  ensure_dir /etc/apt/keyrings 755
  if [[ ! -f /etc/apt/keyrings/docker.asc ]]; then
    curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    log_success "docker apt key installed"
  else
    log_skip "docker apt key present"
  fi
  # shellcheck disable=SC1091
  . /etc/os-release
  codename="${VERSION_CODENAME:-trixie}"
  list=/etc/apt/sources.list.d/docker.list
  want="deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian ${codename} stable"
  if [[ ! -f "$list" ]] || ! grep -Fq "download.docker.com/linux/debian" "$list"; then
    printf '%s\n' "$want" >"$list"
    log_success "docker apt repo → $codename"
  else
    log_skip "docker apt repo present"
  fi
  GAAB_APT_UPDATED=0
  apt_update_once
  apt_install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

systemctl enable --now docker.service
systemctl enable --now containerd.service 2>/dev/null || true

if cfg_bool docker.add_user_to_group true; then
  if getent group docker >/dev/null; then
    if id -nG "$u" | grep -qw docker; then
      log_skip "$u already in docker group"
    else
      usermod -aG docker "$u"
      log_success "added $u to docker (re-login required for group)"
    fi
  fi
fi

# Validation (docker info may need root if user not in group yet)
docker --version
docker compose version
if docker info >/dev/null 2>&1; then
  report_set docker "READY"
  log_success "docker info OK"
else
  report_set docker "DEGRADED"
  log_warning "docker info failed — daemon may still be starting"
fi

# Note: no databases on host
log_info "policy: no host databases in v1 — use compose under /srv/docker"
