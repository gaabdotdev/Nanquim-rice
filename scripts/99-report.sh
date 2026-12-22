#!/usr/bin/env bash
# 99 — final report
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

home="${GAAB_TARGET_HOME:-}"

status_dot() {
  local v="$1"
  case "$v" in
    READY|ACTIVE|OK) printf '● %s' "$v" ;;
    SKIPPED) printf '○ %s' "$v" ;;
    DEGRADED|INSTALLED) printf '◐ %s' "$v" ;;
    *) printf '✗ %s' "$v" ;;
  esac
}

host="$(report_get host "$(cfg hostname)")"
os="$(report_get os "Debian 13")"
kernel="$(report_get kernel "$(uname -r)")"
cpu="$(report_get cpu "?")"
gpu="$(report_get gpu "?")"
ram="$(report_get ram "?")"

ssh_s="$(report_get ssh UNKNOWN)"
docker_s="$(report_get docker UNKNOWN)"
python_s="$(report_get python UNKNOWN)"
node_s="$(report_get node UNKNOWN)"
git_s="$(report_get git UNKNOWN)"
fw_s="$(report_get firewall UNKNOWN)"
hypr_s="$(report_get hyprland UNKNOWN)"
pan_s="$(report_get panacea UNKNOWN)"
oll_s="$(report_get ollama UNKNOWN)"
models_b="$(report_get ollama_models_by_bootstrap 0)"
srv="$(report_get srv MISSING)"
dev="$(report_get home_dev MISSING)"

# Live re-validation where cheap (do not claim READY without checks)
live_ssh="UNKNOWN"
if service_active ssh || service_active sshd; then live_ssh="READY"; else live_ssh="$ssh_s"; fi
live_docker="UNKNOWN"
if command_exists docker && docker info >/dev/null 2>&1; then live_docker="READY"; else live_docker="$docker_s"; fi
live_python="UNKNOWN"
command_exists python3 && live_python="READY" || live_python="$python_s"
live_node="UNKNOWN"
if run_as_user bash -lc 'export PATH="$HOME/.local/bin:$HOME/.local/share/fnm:$PATH"; eval "$(fnm env --shell bash 2>/dev/null)"; command -v node' >/dev/null 2>&1; then
  live_node="READY"
else
  live_node="$node_s"
fi
live_git="UNKNOWN"
command_exists git && live_git="READY" || live_git="$git_s"
live_fw="UNKNOWN"
command_exists ufw && ufw status 2>/dev/null | grep -qi 'Status: active' && live_fw="ACTIVE" || live_fw="$fw_s"
live_hypr="UNKNOWN"
if command_exists Hyprland || command_exists hyprland; then
  live_hypr="READY"
else
  live_hypr="$hypr_s"
fi
live_pan="UNKNOWN"
[[ -f "${home}/.config/panacea/shell.qml" ]] && live_pan="READY" || live_pan="$pan_s"
live_oll="UNKNOWN"
if command_exists ollama && ollama list >/dev/null 2>&1; then live_oll="READY"; else live_oll="$oll_s"; fi

report=$(cat <<EOF
╔══════════════════════════════════════════════╗
║             GAAB HOMELAB READY              ║
╠══════════════════════════════════════════════╣
║ Host       $(printf '%-36s' "$host")║
║ OS         $(printf '%-36s' "$os")║
║ Kernel     $(printf '%-36s' "$kernel")║
║ CPU        $(printf '%-36s' "\${cpu:0:36}")║
║ GPU        $(printf '%-36s' "\${gpu:0:36}")║
║ RAM        $(printf '%-36s' "$ram")║
║                                              ║
║ SSH        $(printf '%-36s' "$(status_dot "$live_ssh")")║
║ Docker     $(printf '%-36s' "$(status_dot "$live_docker")")║
║ Python     $(printf '%-36s' "$(status_dot "$live_python")")║
║ Node       $(printf '%-36s' "$(status_dot "$live_node")")║
║ Git        $(printf '%-36s' "$(status_dot "$live_git")")║
║ Firewall   $(printf '%-36s' "$(status_dot "$live_fw")")║
║ Hyprland   $(printf '%-36s' "$(status_dot "$live_hypr")")║
║ Panacea    $(printf '%-36s' "$(status_dot "$live_pan")")║
║ Ollama     $(printf '%-36s' "$(status_dot "$live_oll")")║
║                                              ║
║ Models     $(printf '%-36s' "$models_b (bootstrap pulls)")║
║                                              ║
║ /srv       $(printf '%-36s' "$srv")║
║ ~/dev      $(printf '%-36s' "$dev")║
║                                              ║
║ Log        $(printf '%-36s' "${GAAB_LOG_FILE:-}")║
║ Installation complete                       ║
╚══════════════════════════════════════════════╝
EOF
)

# Simpler reliable box without nested expansion issues
{
  echo ""
  echo "╔══════════════════════════════════════════════╗"
  echo "║             GAAB HOMELAB READY              ║"
  echo "╠══════════════════════════════════════════════╣"
  printf "║ Host       %-36s║\n" "${host:0:36}"
  printf "║ OS         %-36s║\n" "${os:0:36}"
  printf "║ Kernel     %-36s║\n" "${kernel:0:36}"
  printf "║ CPU        %-36s║\n" "${cpu:0:36}"
  printf "║ GPU        %-36s║\n" "${gpu:0:36}"
  printf "║ RAM        %-36s║\n" "${ram:0:36}"
  echo "║                                              ║"
  printf "║ SSH        %-36s║\n" "$(status_dot "$live_ssh")"
  printf "║ Docker     %-36s║\n" "$(status_dot "$live_docker")"
  printf "║ Python     %-36s║\n" "$(status_dot "$live_python")"
  printf "║ Node       %-36s║\n" "$(status_dot "$live_node")"
  printf "║ Git        %-36s║\n" "$(status_dot "$live_git")"
  printf "║ Firewall   %-36s║\n" "$(status_dot "$live_fw")"
  printf "║ Hyprland   %-36s║\n" "$(status_dot "$live_hypr")"
  printf "║ Panacea    %-36s║\n" "$(status_dot "$live_pan")"
  printf "║ Ollama     %-36s║\n" "$(status_dot "$live_oll")"
  echo "║                                              ║"
  printf "║ Models     %-36s║\n" "${models_b} pulled by bootstrap"
  echo "║                                              ║"
  printf "║ /srv       %-36s║\n" "$srv"
  printf "║ ~/dev      %-36s║\n" "$dev"
  echo "║                                              ║"
  printf "║ Log        %-36s║\n" "$(basename "${GAAB_LOG_FILE:-none}")"
  echo "║ Installation complete                       ║"
  echo "╚══════════════════════════════════════════════╝"
  echo ""
} | tee -a "${GAAB_LOG_FILE:-/dev/null}"

ensure_dir "$(state_dir)" 755
date -Is >"$(state_dir)/last-success"
report_set report "OK"
