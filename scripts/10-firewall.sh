#!/usr/bin/env bash
# 10 — UFW firewall (deny in / allow out + SSH)
#
# Docker note: the Docker daemon manipulates iptables/nft independently of UFW.
# Published container ports may be reachable even when UFW appears locked down.
# Prefer binding compose ports to 127.0.0.1 or using a reverse proxy on the host.
# See docs/firewall-docker.md
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

apt_install ufw

# Default policies
ufw --force default deny incoming
ufw --force default allow outgoing
log_success "ufw defaults: deny in / allow out"

if cfg_bool firewall.allow_ssh true; then
  port="$(cfg ssh.port 22)"
  if ufw status | grep -q "${port}/tcp"; then
    log_skip "ufw already allows ${port}/tcp"
  else
    ufw allow "${port}/tcp" comment 'gaab-homelab ssh'
    log_success "ufw allow ${port}/tcp"
  fi
fi

# Optional extra TCP ports from JSON list in CFG_FIREWALL_ALLOW_TCP
extra="$(cfg firewall.allow_tcp '[]')"
if [[ "$extra" != "[]" && -n "$extra" ]]; then
  python3 - "$extra" <<'PY' | while read -r p; do
import json,sys
for x in json.loads(sys.argv[1]):
    print(x)
PY
    [[ -z "$p" ]] && continue
    ufw allow "${p}/tcp" comment "gaab-homelab extra" || true
    log_success "ufw allow ${p}/tcp"
  done
fi

# Enable non-interactively
ufw --force enable
systemctl enable ufw.service 2>/dev/null || true

ensure_dir /opt/gaab/docs 755
install -m 644 "$ROOT/docs/firewall-docker.md" /opt/gaab/docs/firewall-docker.md 2>/dev/null \
  || cp "$ROOT/docs/firewall-docker.md" /opt/gaab/docs/ 2>/dev/null || true

if ufw status | grep -qi 'Status: active'; then
  report_set firewall "ACTIVE"
  log_success "ufw active"
else
  report_set firewall "FAILED"
  exit 1
fi
