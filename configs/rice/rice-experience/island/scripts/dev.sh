#!/usr/bin/env bash
# Ferramentas de desenvolvimento da RICE Island.
# Uso: scripts/dev.sh [argumentos de "rice island dev"]
set -euo pipefail

ISLAND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_ROOT="$(cd "$ISLAND_DIR/../.." && pwd)"

if [ "$#" -eq 0 ]; then
    exec "$REPO_ROOT/rice" island dev
fi
exec "$REPO_ROOT/rice" island dev "$@"
