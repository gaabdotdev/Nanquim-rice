#!/usr/bin/env bash
# Seleção de arquivos para o shell.
#
# O kitten choose-files foi adicionado no Kitty 0.45.0 e não existe no
# Kitty 0.41.1 do Debian. Este script oferece a mesma tarefa com fzf,
# que já faz parte das ferramentas do módulo.
#
# Uso:
#   choose-files.sh [files|dirs|all] [--multi] [--directory CAMINHO]
#
# A saída contém um caminho por linha, adequado para substituição de comando:
#   arquivos=$(rice-terminal choose files --multi)

set -Eeuo pipefail

mode="files"
multi=0
directory="."

while [[ $# -gt 0 ]]; do
    case "$1" in
        files|dirs|all) mode="$1" ;;
        --multi|-m) multi=1 ;;
        --directory)
            [[ $# -ge 2 ]] || { printf 'choose-files: --directory exige um caminho.\n' >&2; exit 2; }
            directory="$2"
            shift
            ;;
        -h|--help)
            sed -n '2,12p' "$0"
            exit 0
            ;;
        *)
            printf 'choose-files: argumento desconhecido: %s\n' "$1" >&2
            exit 2
            ;;
    esac
    shift
done

command -v fzf >/dev/null 2>&1 || {
    printf 'choose-files: fzf não está instalado.\n' >&2
    exit 1
}
[[ -d "$directory" ]] || {
    printf 'choose-files: diretório inexistente: %s\n' "$directory" >&2
    exit 1
}

finder() {
    local type="$1"
    if command -v fd >/dev/null 2>&1; then
        fd --hidden --exclude .git --type "$type" . "$directory"
    elif command -v fdfind >/dev/null 2>&1; then
        fdfind --hidden --exclude .git --type "$type" . "$directory"
    elif [[ "$type" == d ]]; then
        find "$directory" -name .git -prune -o -type d -print
    elif [[ "$type" == f ]]; then
        find "$directory" -name .git -prune -o -type f -print
    else
        find "$directory" -name .git -prune -o -print
    fi
}

case "$mode" in
    files) list="$(finder f)" ;;
    dirs) list="$(finder d)" ;;
    all)
        if command -v fd >/dev/null 2>&1; then
            list="$(fd --hidden --exclude .git . "$directory")"
        elif command -v fdfind >/dev/null 2>&1; then
            list="$(fdfind --hidden --exclude .git . "$directory")"
        else
            list="$(find "$directory" -name .git -prune -o -print)"
        fi
        ;;
esac

preview='if [ -d {} ]; then
  if command -v eza >/dev/null 2>&1; then eza --all --group-directories-first {}; else ls -la {}; fi
elif command -v kitten >/dev/null 2>&1 && [ "${TERM:-}" = "xterm-kitty" ] && [[ {} =~ \.(png|jpe?g|gif|webp|bmp)$ ]]; then
  kitten icat --transfer-mode=stream --place="${FZF_PREVIEW_COLUMNS}x${FZF_PREVIEW_LINES}@0x0" {}
elif command -v bat >/dev/null 2>&1; then
  bat --color=always --style=numbers --line-range=:300 {}
elif command -v batcat >/dev/null 2>&1; then
  batcat --color=always --style=numbers --line-range=:300 {}
else
  head -n 300 {}
fi'

args=(--prompt "Selecionar $mode > " --preview "$preview" --preview-window 'right:55%')
[[ "$multi" -eq 1 ]] && args+=(--multi)

if [[ -z "$list" ]]; then
    printf 'choose-files: nenhum item encontrado em %s.\n' "$directory" >&2
    exit 1
fi

printf '%s\n' "$list" | fzf "${args[@]}" || {
    status=$?
    # fzf retorna 130 quando a seleção é cancelada e 1 quando não há resultado.
    if [[ "$status" -eq 130 || "$status" -eq 1 ]]; then
        exit 0
    fi
    exit "$status"
}
