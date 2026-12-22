#!/usr/bin/env bash
# Inicia o mako somente quando ele está instalado e nenhum outro daemon
# possui o nome org.freedesktop.Notifications na sessão.

set -u

if ! command -v mako >/dev/null 2>&1; then
    echo "mako não está instalado; nenhum daemon de notificações foi iniciado."
    exit 0
fi

if command -v busctl >/dev/null 2>&1; then
    if busctl --user status org.freedesktop.Notifications >/dev/null 2>&1; then
        echo "Já existe um daemon de notificações registrado no D-Bus."
        exit 0
    fi
fi

if pgrep -u "$(id -u)" -x mako >/dev/null 2>&1; then
    echo "mako já está em execução."
    exit 0
fi

config="${XDG_CONFIG_HOME:-$HOME/.config}/mako/config"
if [[ -f "$config" ]]; then
    setsid -f mako --config "$config" >/dev/null 2>&1
else
    setsid -f mako >/dev/null 2>&1
fi
echo "mako iniciado."
