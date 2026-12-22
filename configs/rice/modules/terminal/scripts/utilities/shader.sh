#!/usr/bin/env bash
# Efeitos visuais opcionais do Kitty.
# Abre uma janela separada. A configuração normal não é alterada.

set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
SHADERS="$ROOT/kitty/deep-atlantic/shaders"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/kitty/kitty.conf"

# A cópia instalada em ~/.local/share/rice-terminal não contém os shaders.
# Nesse caso, usa a configuração Deep Atlantic instalada pelo deployment.
if [[ ! -f "$SHADERS/cursor-trail.conf" && -f "${XDG_CONFIG_HOME:-$HOME/.config}/kitty/rice/deep-atlantic/shaders/cursor-trail.conf" ]]; then
    SHADERS="${XDG_CONFIG_HOME:-$HOME/.config}/kitty/rice/deep-atlantic/shaders"
fi

case "${1:-list}" in
    list)
        cat <<'EOF'
Efeitos opcionais no Kitty 0.41.1:

  cursor-trail   disponível, recurso nativo cursor_trail
                 rice-terminal shader cursor-trail

  Inside the Matrix, Northern Lights, Spotlight e Pond Ripple
                 indisponíveis: o Kitty 0.41.1 não carrega shaders de
                 pós-processamento definidos pelo usuário.

Nenhum efeito é ativado na configuração principal.
EOF
        ;;
    cursor-trail)
        shift
        args=(kitty --class rice-shader-cursor-trail --title "Cursor trail")
        [[ -f "$CONFIG" ]] && args+=(--config "$CONFIG")
        args+=(--config "$SHADERS/cursor-trail.conf")
        if [[ "${1:-}" == "--print" ]]; then
            printf '%q ' "${args[@]}"
            printf '\n'
            exit 0
        fi
        exec "${args[@]}" "$@"
        ;;
    *)
        printf 'Efeito indisponível ou desconhecido: %s\n' "$1" >&2
        printf 'Use: rice-terminal shader list\n' >&2
        exit 2
        ;;
esac
