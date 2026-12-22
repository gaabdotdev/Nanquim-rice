#!/usr/bin/env bash
# Monitor simples do sistema para o painel do Kitty.
# Usa apenas /proc e comandos básicos. Atualiza a cada 2 segundos.
# Encerrar com Ctrl+C ou fechando o painel.

set -u

interval="${RICE_MONITOR_INTERVAL:-2}"

read_cpu() {
    awk '/^cpu / { idle = $5 + $6; total = 0; for (i = 2; i <= NF; i++) total += $i; print idle, total; exit }' /proc/stat
}

previous="$(read_cpu)"

while true; do
    sleep "$interval"
    current="$(read_cpu)"
    read -r idle_before total_before <<<"$previous"
    read -r idle_now total_now <<<"$current"
    previous="$current"

    cpu="$(awk -v i1="$idle_before" -v t1="$total_before" -v i2="$idle_now" -v t2="$total_now" \
        'BEGIN { dt = t2 - t1; if (dt <= 0) { print "0.0" } else { printf "%.1f", (1 - (i2 - i1) / dt) * 100 } }')"

    memory="$(awk '
        /^MemTotal:/ { total = $2 }
        /^MemAvailable:/ { available = $2 }
        END { if (total > 0) printf "%.1f%% de %.1f GiB", (total - available) / total * 100, total / 1048576 }
    ' /proc/meminfo)"

    load="$(cut -d' ' -f1-3 /proc/loadavg)"
    uptime_text="$(awk '{ d = int($1 / 86400); h = int(($1 % 86400) / 3600); m = int(($1 % 3600) / 60); printf "%dd %dh %dm", d, h, m }' /proc/uptime)"

    disk="$(df -h --output=pcent,avail / 2>/dev/null | awk 'NR == 2 { printf "%s usado, %s livre", $1, $2 }')"

    clear
    printf 'Monitor do sistema — %s\n\n' "$(date '+%Y-%m-%d %H:%M:%S')"
    printf '  CPU          %s%%\n' "$cpu"
    printf '  Memória      %s\n' "$memory"
    printf '  Carga        %s\n' "$load"
    printf '  Disco /      %s\n' "$disk"
    printf '  Atividade    %s\n' "$uptime_text"
done
