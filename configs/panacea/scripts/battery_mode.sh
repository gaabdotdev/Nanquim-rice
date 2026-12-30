#!/usr/bin/env bash
# Toggle a lighter visual profile. Does not suspend or change sleep policy.
set -euo pipefail
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/panacea"
STATE="$STATE_DIR/battery-mode"
mkdir -p "$STATE_DIR"

notify() {
  notify-send -a Nanquim "Battery mode" "$1" >/dev/null 2>&1 || true
}

hypr_eval() {
  hyprctl eval "$1" >/dev/null 2>&1 || true
}

on() {
  hypr_eval 'hl.config({ animations = { enabled = false }, decoration = { blur = { enabled = false }, shadow = { enabled = false } } })'
  if command -v powerprofilesctl >/dev/null 2>&1; then
    powerprofilesctl set power-saver >/dev/null 2>&1 || true
  fi
  echo on > "$STATE"
  notify "On"
}

off() {
  hyprctl reload >/dev/null 2>&1 || true
  rm -f "$STATE"
  notify "Off"
}

case "${1:-toggle}" in
  status) [[ -f "$STATE" ]] && echo on || echo off ;;
  on) on ;;
  off) off ;;
  toggle) [[ -f "$STATE" ]] && off || on ;;
  *) echo "usage: battery_mode.sh [toggle|on|off|status]" >&2; exit 1 ;;
esac
