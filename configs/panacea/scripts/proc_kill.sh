#!/usr/bin/env bash
# Send SIGTERM or SIGKILL to one PID owned by the current user.
set -euo pipefail
pid="${1:-}"
mode="${2:-term}"
[[ "$pid" =~ ^[0-9]+$ ]] || { echo '{"ok":false,"error":"bad pid"}'; exit 1; }
[[ "$pid" -gt 1 ]] || { echo '{"ok":false,"error":"refusing pid"}'; exit 1; }
owner="$(ps -o user= -p "$pid" 2>/dev/null | tr -d ' ' || true)"
[[ "$owner" == "$USER" ]] || { echo '{"ok":false,"error":"not your process"}'; exit 1; }
if [[ "$mode" == "kill" ]]; then
  kill -KILL "$pid"
else
  kill -TERM "$pid"
fi
echo '{"ok":true}'
