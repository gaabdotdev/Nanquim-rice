#!/usr/bin/env bash
# Terminal de acesso rápido.
# Uso: quick-access.sh [toggle|show|hide|status|stop]
#      quick-access.sh run [--tab|--window] -- COMANDO [argumentos]
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" quick-access "$@"
