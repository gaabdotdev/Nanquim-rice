#!/usr/bin/env bash
# Abre um painel do Kitty executando o CAVA.
# Uso: cava.sh [--edge top|bottom|left|right|center|none] [--layer CAMADA] [--dry-run]
# Encerrar: rice-terminal panel stop cava
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" panel cava "$@"
