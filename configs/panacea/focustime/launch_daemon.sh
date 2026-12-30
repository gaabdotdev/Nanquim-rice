#!/usr/bin/env bash
# Inicia o registro de uso dos aplicativos do FocusTime, sem abrir uma segunda cópia.
DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
export QS_STATE_FOCUSTIME="${QS_STATE_FOCUSTIME:-$HOME/.local/state/quickshell/focustime}"
export QS_RUN_FOCUSTIME="${QS_RUN_FOCUSTIME:-${XDG_RUNTIME_DIR:-/tmp}/quickshell/focustime}"
mkdir -p "$QS_STATE_FOCUSTIME" "$QS_RUN_FOCUSTIME"

exec 9>"$QS_RUN_FOCUSTIME/daemon.lock"
if ! flock -n 9; then
    exit 0
fi
exec python3 "$DIR/focus_daemon.py"
