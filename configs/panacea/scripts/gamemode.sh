#!/usr/bin/env bash
# Toggle a reversible gaming profile. Does not change sleep policy.
set -euo pipefail
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/panacea"
STATE="$STATE_DIR/gaming-mode"
SNAP="$STATE_DIR/gaming-mode.snapshot"
mkdir -p "$STATE_DIR"

notify() {
  notify-send -a Nanquim "Gaming mode" "$1" >/dev/null 2>&1 || true
}

opt_int() {
  hyprctl -j getoption "$1" 2>/dev/null | python3 -c 'import json,sys
try:
    data=json.load(sys.stdin)
except Exception:
    data={}
print(data.get("int", data.get("custom", "")))' || true
}

hypr_eval() {
  hyprctl eval "$1" >/dev/null 2>&1 || true
}

snapshot() {
  opt_int animations:enabled > "$SNAP.anim"
  opt_int decoration:blur:enabled > "$SNAP.blur"
  opt_int general:gaps_in > "$SNAP.gapsin"
  opt_int general:gaps_out > "$SNAP.gapsout"
  opt_int decoration:rounding > "$SNAP.round"
}

apply_on() {
  snapshot
  hypr_eval 'hl.config({ animations = { enabled = false }, decoration = { blur = { enabled = false }, rounding = 0 }, general = { gaps_in = 0, gaps_out = 0, allow_tearing = true } })'
  if command -v powerprofilesctl >/dev/null 2>&1; then
    powerprofilesctl set performance >/dev/null 2>&1 || true
  fi
  echo on > "$STATE"
  notify "On"
}

apply_off() {
  if [[ -f "$SNAP.anim" ]]; then
    anim="$(tr -d '[:space:]' < "$SNAP.anim")"
    blur="$(tr -d '[:space:]' < "$SNAP.blur")"
    gapsin="$(tr -d '[:space:]' < "$SNAP.gapsin")"
    gapsout="$(tr -d '[:space:]' < "$SNAP.gapsout")"
    round="$(tr -d '[:space:]' < "$SNAP.round")"
    [[ "$anim" == "0" ]] && anim=false || anim=true
    [[ "$blur" == "0" ]] && blur=false || blur=true
    [[ "$gapsin" =~ ^-?[0-9]+$ ]] || gapsin=5
    [[ "$gapsout" =~ ^-?[0-9]+$ ]] || gapsout=10
    [[ "$round" =~ ^-?[0-9]+$ ]] || round=0
    hypr_eval "hl.config({ animations = { enabled = ${anim} }, decoration = { blur = { enabled = ${blur} }, rounding = ${round} }, general = { gaps_in = ${gapsin}, gaps_out = ${gapsout}, allow_tearing = false } })"
  else
    hyprctl reload >/dev/null 2>&1 || true
  fi
  rm -f "$STATE"
  notify "Off"
}

case "${1:-toggle}" in
  status) [[ -f "$STATE" ]] && echo on || echo off ;;
  on) apply_on ;;
  off) apply_off ;;
  toggle) [[ -f "$STATE" ]] && apply_off || apply_on ;;
  *) echo "usage: gamemode.sh [toggle|on|off|status]" >&2; exit 1 ;;
esac
