#!/usr/bin/env bash
# Wrapper reutilizável para a API de controle remoto do Kitty.
#
# Uso:
#   kitty-rc.sh start [--instance NOME]
#   kitty-rc.sh stop [--instance NOME]
#   kitty-rc.sh status
#   kitty-rc.sh cleanup
#   kitty-rc.sh [--instance NOME] ls|processes|text|title|tab|split|window|send|run|layout|session
#   kitty-rc.sh [--instance NOME] call COMANDO [argumentos]
#
# A comunicação usa somente socket Unix em $XDG_RUNTIME_DIR/rice-terminal.
# Endereços TCP são recusados. Comandos que alteram a aparência são recusados
# por `call`.
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" remote "$@"
