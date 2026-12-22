#!/usr/bin/env bash
# 09 — OpenSSH server (harden without destroying existing auth)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

apt_install openssh-server

port="$(cfg ssh.port 22)"
permit_root="$(cfg ssh.permit_root_login false)"
case "${permit_root,,}" in
  true|yes|1) root_val="prohibit-password" ;; # still no password root; keys only if ever enabled
  *) root_val="no" ;;
esac
# Spec: root login disabled
root_val="no"

DROPIN_DIR=/etc/ssh/sshd_config.d
ensure_dir "$DROPIN_DIR" 755
DROPIN="$DROPIN_DIR/99-gaab-homelab.conf"

content=$(cat <<EOF
# Managed by gaab-homelab — safe defaults; does not remove user keys.
Port ${port}
PermitRootLogin ${root_val}
PubkeyAuthentication yes
PasswordAuthentication $(cfg_bool ssh.password_authentication true && echo yes || echo no)
KbdInteractiveAuthentication no
X11Forwarding no
AllowAgentForwarding yes
ClientAliveInterval 60
ClientAliveCountMax 3
EOF
)

if [[ -f "$DROPIN" ]] && [[ "$(cat "$DROPIN")" == "$content" ]]; then
  log_skip "sshd drop-in already applied"
else
  backup_file "$DROPIN" >/dev/null || true
  printf '%s\n' "$content" >"$DROPIN"
  chmod 644 "$DROPIN"
  log_success "wrote $DROPIN"
fi

# Permissions on user .ssh — never delete keys
u="${GAAB_TARGET_USER:?}"
home="${GAAB_TARGET_HOME:?}"
if [[ -d "$home/.ssh" ]]; then
  chmod 700 "$home/.ssh" || true
  chown -R "$u:$u" "$home/.ssh" || true
  [[ -f "$home/.ssh/authorized_keys" ]] && chmod 600 "$home/.ssh/authorized_keys" || true
  log_skip "preserved existing ~/.ssh keys/permissions"
fi

sshd -t
systemctl enable --now ssh.service || systemctl enable --now sshd.service

if service_active ssh || service_active sshd; then
  report_set ssh "READY"
  log_success "sshd active (PermitRootLogin=no)"
else
  report_set ssh "FAILED"
  exit 1
fi
