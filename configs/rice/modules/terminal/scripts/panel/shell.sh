#!/usr/bin/env bash
# Abre um painel do Kitty executando um shell auxiliar.
# Uso: shell.sh [--edge top|bottom|left|right|center|none] [--layer CAMADA] [--dry-run]
# Encerrar: rice-terminal panel stop shell
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" panel shell "$@"
