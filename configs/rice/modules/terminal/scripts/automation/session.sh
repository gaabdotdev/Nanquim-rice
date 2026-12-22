#!/usr/bin/env bash
# Sessões do Kitty.
# Uso: session.sh list
#      session.sh general|development|homelab|ai-lab [--directory CAMINHO] [--print]
#      session.sh save ARQUIVO [--instance NOME]
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" session "$@"
