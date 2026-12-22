#!/usr/bin/env bash
# Compara alterações do Git com kitten diff.
# A ferramenta é configurada somente para esta execução.
# ~/.gitconfig e a configuração do repositório não são alterados.
#
# Uso:
#   git-kitty-diff.sh [argumentos do git difftool]
#   git-kitty-diff.sh files ARQUIVO_ESQUERDO ARQUIVO_DIREITO
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$here/../../bin/rice-terminal" diff "$@"
