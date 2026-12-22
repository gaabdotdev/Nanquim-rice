#!/usr/bin/env bash
# Bloqueia a sessão com o bloqueador disponível.
# Preferência: hyprlock. Alternativa instalada neste sistema: swaylock.
# Não inicia uma segunda instância se a sessão já estiver bloqueada.

set -u

if command -v hyprlock >/dev/null 2>&1; then
    if pidof hyprlock >/dev/null 2>&1; then
        echo "hyprlock já está em execução."
        exit 0
    fi
    config="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprlock.conf"
    if [[ -f "$config" ]]; then
        setsid -f hyprlock --config "$config" >/dev/null 2>&1
    else
        setsid -f hyprlock >/dev/null 2>&1
    fi
    echo "Sessão bloqueada com hyprlock."
    exit 0
fi

if command -v swaylock >/dev/null 2>&1; then
    if pidof swaylock >/dev/null 2>&1; then
        echo "swaylock já está em execução."
        exit 0
    fi
    setsid -f swaylock >/dev/null 2>&1
    echo "Sessão bloqueada com swaylock. hyprlock não está instalado."
    exit 0
fi

echo "Nenhum bloqueador de sessão encontrado: hyprlock e swaylock estão ausentes." >&2
exit 3
