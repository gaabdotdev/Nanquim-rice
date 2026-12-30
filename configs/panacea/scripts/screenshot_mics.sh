#!/usr/bin/env bash
# Lista as entradas de microfone para a gravação da captura de tela: nome|descrição.
pactl list sources short 2>/dev/null | awk '{print $2}' | grep -v '\.monitor$' | while IFS= read -r name; do
    desc=$(pactl list sources 2>/dev/null | awk -v n="$name" '/^Name:/ { found = ($2 == n) } found && /Description:/ { sub(/^[[:space:]]*Description:[[:space:]]*/, ""); print; exit }')
    printf '%s|%s\n' "$name" "${desc:-$name}"
done
