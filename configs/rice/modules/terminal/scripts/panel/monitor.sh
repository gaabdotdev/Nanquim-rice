#!/usr/bin/env bash
# Abre um painel do Kitty executando o monitor simples do sistema.
# Uso: monitor.sh [--edge top|bottom|left|right|center|none] [--layer CAMADA] [--dry-run]
# Encerrar: rice-terminal panel stop monitor
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" panel monitor "$@"
