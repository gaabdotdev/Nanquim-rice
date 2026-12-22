#!/usr/bin/env bash
# Verifica o protocolo gráfico do Kitty com kitten icat.
# Deve ser executado dentro de uma janela do Kitty.
#
# Uso:
#   graphics-test.sh
#   graphics-test.sh IMAGEM
set -Eeuo pipefail

here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
fixtures="$here/../../tests/fixtures"

command -v kitten >/dev/null 2>&1 || {
    printf 'graphics-test: kitten não encontrado.\n' >&2
    exit 1
}

if [[ "${TERM:-}" != "xterm-kitty" && -z "${KITTY_WINDOW_ID:-}" ]]; then
    printf 'graphics-test: execute este teste dentro de uma janela do Kitty.\n' >&2
    printf 'TERM atual: %s\n' "${TERM:-indefinido}" >&2
    exit 1
fi

printf 'Detecção do suporte a imagens:\n'
if kitten icat --detect-support; then
    printf 'O terminal respondeu que aceita o protocolo gráfico.\n'
else
    printf 'O terminal não confirmou suporte ao protocolo gráfico.\n' >&2
    exit 1
fi

if [[ $# -ge 1 ]]; then
    kitten icat "$@"
    exit $?
fi

printf '\nImagem opaca:\n'
kitten icat "$fixtures/opaque.png"
printf '\nImagem com transparência:\n'
kitten icat "$fixtures/transparent.png"
printf '\nImagem com transparência composta sobre um fundo informado:\n'
kitten icat --background '#1b2b34' "$fixtures/transparent.png"
printf '\nImagem por placeholder Unicode, método usado por aplicações TUI:\n'
kitten icat --unicode-placeholder "$fixtures/transparent.png"
printf '\nTeste concluído.\n'
