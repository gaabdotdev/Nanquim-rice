#!/usr/bin/env bash
# Inicia a RICE Island em modo de prévia e percorre as seis transições.
# Uso: scripts/preview.sh [idle|compact|expanded]
set -euo pipefail

ISLAND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_ROOT="$(cd "$ISLAND_DIR/../.." && pwd)"
STATE="${1:-idle}"

"$REPO_ROOT/rice" island restart >/dev/null
"$REPO_ROOT/rice" island dev state "$STATE"
if [ "$STATE" = "idle" ]; then
    "$REPO_ROOT/rice" island dev transitions
fi
"$REPO_ROOT/rice" island status
echo "Para encerrar: $REPO_ROOT/rice island stop"
