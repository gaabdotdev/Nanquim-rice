#!/usr/bin/env bash
# Recebe o conteúdo copiado pela entrada padrão e o entrega ao cliphist
# somente quando o histórico está habilitado e a captura não está pausada.
# O conteúdo não é escrito em logs.

set -u

state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/rice/clipboard"
state_file="$state_dir/state.json"
module_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
config_file="${XDG_CONFIG_HOME:-$HOME/.config}/rice/clipboard.yaml"
if [[ ! -f "$config_file" ]]; then
    config_file="$module_dir/config/clipboard.yaml"
fi

decision="$(python3 - "$state_file" "$config_file" <<'PY'
import json
import sys
from pathlib import Path

import yaml

state_path = Path(sys.argv[1])
config_path = Path(sys.argv[2])
enabled = True
max_items = 200
try:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    history = config.get("history") or {}
    enabled = bool(history.get("enabled", True))
    max_items = int(history.get("max_items", 200))
except Exception:
    pass
paused = False
try:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    paused = bool(state.get("paused", False))
    if state.get("history_enabled") is False:
        enabled = False
except Exception:
    pass
max_items = max(1, min(max_items, 750))
print(("store" if enabled and not paused else "skip") + f" {max_items}")
PY
)"

action="${decision%% *}"
max_items="${decision##* }"

if [[ "$action" != "store" ]]; then
    cat >/dev/null
    exit 0
fi

if ! command -v cliphist >/dev/null 2>&1; then
    cat >/dev/null
    exit 0
fi

exec cliphist -max-items "$max_items" store
