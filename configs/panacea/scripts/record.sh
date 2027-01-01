#!/bin/bash
# Запись экрана для пилюли (wf-recorder).
#
#   start FPS DIR SYS MIC MIC_DEV [OUTPUT] [MODE] [TARGET] -> начать
#       SYS/MIC — 0|1, писать ли звук системы и микрофон
#       MIC_DEV — имя источника pactl ("" = источник по умолчанию)
#       MODE — screen (по умолчанию) | workspace
#       TARGET — id рабочего стола для MODE=workspace
#   workspace WS_ID FPS DIR SYS MIC [MIC_DEV] -> изолированная запись стола
#   pause                         -> пауза/продолжить (SIGSTOP/SIGCONT)
#   stop                          -> закончить, печатает путь к файлу
#   status                        -> idle | rec|PID|СТАРТ|ПАУЗА|ФАЙЛ|WORKSPACE|MODE|TARGET
#                                         | paused|PID|СТАРТ|ПАУЗА|ФАЙЛ|WORKSPACE|MODE|TARGET
#   mics                          -> список микрофонов: имя|описание
#
# Пауза сделана остановкой процесса: своей паузы у wf-recorder нет.
# Система+микрофон одновременно — через временный null-sink, в который
# заворачиваются оба источника: wf-recorder умеет писать только одно
# устройство.
#
# Изолированная запись стола: Hyprland создаёт headless-выход WS_REC, целевой
# workspace переносится на него, а wf-recorder пишет только WS_REC. Физический
# монитор остаётся свободным — можно переключать столы и работать дальше.
# При остановке (или при очистке осиротевшего выхода) workspace возвращается
# на исходный физический монитор, а WS_REC удаляется.

STATE_DIR="${XDG_RUNTIME_DIR:-/tmp}/panacea"
STATE="$STATE_DIR/record.state"
WS_STATE="${PANACEA_WS_STATE:-/tmp/panacea-rec-ws.state}"
WS_MON="WS_REC"
mkdir -p "$STATE_DIR"

# Оболочка запускает нас через `sh -c`, и PATH при этом бывает урезанным —
# тогда даже установленный wf-recorder (а с ним pactl, ffmpeg) не находится, и
# запись «нажимается, но ничего не происходит». Дополняем PATH обычными
# местами, где лежат бинарники.
PATH="$PATH:/usr/bin:/usr/local/bin:$HOME/.local/bin:/bin:/usr/sbin:/sbin:/opt/bin"
export PATH

# Ищем wf-recorder где угодно: в PATH, в типичных каталогах, у flatpak, и в
# последнюю очередь — полным (но ограниченным) поиском по диску. Путь кладём
# в WF_REC. Так запись работает, где бы бинарник ни лежал.
find_recorder() {
    local p
    p=$(command -v wf-recorder 2>/dev/null) && { printf '%s\n' "$p"; return 0; }
    for p in /usr/bin/wf-recorder /usr/local/bin/wf-recorder \
             "$HOME/.local/bin/wf-recorder" /opt/*/bin/wf-recorder \
             /var/lib/flatpak/exports/bin/*wf-recorder* \
             "$HOME/.local/share/flatpak/exports/bin/"*wf-recorder*; do
        [ -x "$p" ] && { printf '%s\n' "$p"; return 0; }
    done
    p=$(find /usr /opt "$HOME/.local" -maxdepth 5 -name 'wf-recorder' -type f \
            2>/dev/null | head -1)
    [ -n "$p" ] && { printf '%s\n' "$p"; return 0; }
    return 1
}

read_state() {
    PID=""; STARTED=""; PAUSED_AT=""; PAUSED_TOTAL=0; FILE=""; MODULES=""; WORKSPACE=""
    REC_MODE=""; TARGET_WS=""
    [ -f "$STATE" ] || return 1
    # shellcheck disable=SC1090
    . "$STATE"
    [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null
}

write_state() {
    cat > "$STATE" <<EOF
PID=$PID
STARTED=$STARTED
PAUSED_AT=$PAUSED_AT
PAUSED_TOTAL=$PAUSED_TOTAL
FILE="$FILE"
MODULES="$MODULES"
WORKSPACE="${WORKSPACE:-}"
REC_MODE="${REC_MODE:-screen}"
TARGET_WS="${TARGET_WS:-}"
EOF
}

current_workspace() {
    hyprctl activeworkspace -j 2>/dev/null | python3 -c 'import json,sys
try:
    print(json.load(sys.stdin).get("id") or "")
except Exception:
    print("")
' 2>/dev/null
}

# монитор текущего вывода = «звук системы»
default_monitor() {
    local sink
    sink=$(pactl get-default-sink 2>/dev/null)
    [ -n "$sink" ] && printf '%s.monitor\n' "$sink"
}

default_mic() { pactl get-default-source 2>/dev/null; }

unload_modules() {
    local ids="$1"
    for id in $ids; do pactl unload-module "$id" 2>/dev/null; done
}

# --------------------------------------------------------- Hyprland helpers
HYPR_LUA=""

# hyprctl может вернуть код 0 даже при ошибке разбора Lua-диспетчера,
# поэтому проверяем именно ответ: должен быть ok и не быть error.
hypr_dispatch_ok() {
    local out
    out=$(hyprctl dispatch "$@" 2>&1)
    case "${out,,}" in
        *ok*)
            case "${out,,}" in
                *error*|*exception*) return 1 ;;
                *) return 0 ;;
            esac
            ;;
        *) return 1 ;;
    esac
}

is_lua() {
    if [ -n "$HYPR_LUA" ]; then
        [ "$HYPR_LUA" = "1" ]
        return
    fi
    if hypr_dispatch_ok 'hl.dsp.no_op()'; then
        HYPR_LUA=1
        return 0
    fi
    HYPR_LUA=0
    return 1
}

monitor_exists() {
    local name="$1"
    hyprctl monitors -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(1)
sys.exit(0 if any(m.get("name") == sys.argv[1] for m in data) else 1)
' "$name"
}

workspace_exists() {
    local wid="$1"
    hyprctl workspaces -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    wid = int(sys.argv[1])
except Exception:
    sys.exit(1)
sys.exit(0 if any(w.get("id") == wid for w in data) else 1)
' "$wid"
}

workspace_monitor() {
    local wid="$1"
    hyprctl workspaces -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    wid = int(sys.argv[1])
except Exception:
    sys.exit(0)
for w in data:
    if w.get("id") == wid:
        print(w.get("monitor", ""))
        break
' "$wid"
}

focused_monitor_name() {
    hyprctl monitors -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for m in data:
    if m.get("focused"):
        print(m.get("name", ""))
        break
' 2>/dev/null
}

first_physical_monitor() {
    hyprctl monitors -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for m in data:
    name = m.get("name", "")
    if name and name != sys.argv[1]:
        print(name)
        break
' "$WS_MON" 2>/dev/null
}

workspaces_with_windows_on() {
    local mon="$1"
    hyprctl workspaces -j 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for w in data:
    if w.get("monitor") == sys.argv[1] and int(w.get("windows", 0) or 0) > 0:
        print(w.get("id"))
' "$mon" 2>/dev/null
}

focus_monitor() {
    local mon="$1"
    [ -n "$mon" ] || return 1
    if is_lua; then
        hypr_dispatch_ok "hl.dsp.focus({ monitor = \"$mon\" })"
    else
        hypr_dispatch_ok focusmonitor "$mon"
    fi
}

workspace_move_to_monitor() {
    local wid="$1" mon="$2"
    case "$wid" in ''|*[!0-9]*) return 1 ;; esac
    [ -n "$mon" ] || return 1
    if is_lua; then
        hypr_dispatch_ok "hl.dsp.workspace.move({ workspace = $wid, monitor = \"$mon\" })"
    else
        hypr_dispatch_ok moveworkspacetomonitor "$wid" "$mon"
    fi
}

write_ws_state() {
    {
        printf 'WS_TARGET=%q\n' "$WS_TARGET"
        printf 'WS_ORIG_MON=%q\n' "$WS_ORIG_MON"
        printf 'WS_FOCUS_MON=%q\n' "$WS_FOCUS_MON"
        printf 'WS_MON=%q\n' "$WS_MON"
    } > "$WS_STATE"
}

remove_virtual_monitor() {
    monitor_exists "$WS_MON" || return 0
    hyprctl output remove "$WS_MON" >/dev/null 2>&1 || true
    for _ in $(seq 1 20); do
        monitor_exists "$WS_MON" || return 0
        sleep 0.05
    done
    return 1
}

# Вернуть целевой workspace на физический монитор, убрать headless-выход и
# файл состояния. Идемпотентно: можно звать из stop, status, start и trap.
cleanup_virtual_workspace() {
    local target="" orig="" focus="" mon="$WS_MON" w phys
    local saved_target="$WS_TARGET" saved_orig="$WS_ORIG_MON"
    local saved_focus="$WS_FOCUS_MON" saved_mon="$WS_MON"
    if [ -f "$WS_STATE" ]; then
        # shellcheck disable=SC1090
        . "$WS_STATE"
        target="${WS_TARGET:-}"
        orig="${WS_ORIG_MON:-}"
        focus="${WS_FOCUS_MON:-}"
        mon="${WS_MON:-$mon}"
        WS_TARGET="$saved_target"
        WS_ORIG_MON="$saved_orig"
        WS_FOCUS_MON="$saved_focus"
        WS_MON="$saved_mon"
    fi
    # helper-ы ниже читают WS_MON; на время очистки подставляем нужное имя
    WS_MON="$mon"

    # Осиротевший выход без файла состояния: вернуть всё, что на нём есть.
    if [ -n "$target" ] && [ -n "$orig" ] && workspace_exists "$target"; then
        if monitor_exists "$orig"; then
            workspace_move_to_monitor "$target" "$orig" || true
        fi
    fi

    if monitor_exists "$mon"; then
        phys="$orig"
        if [ -z "$phys" ] || ! monitor_exists "$phys"; then
            phys=$(first_physical_monitor)
        fi
        if [ -n "$phys" ]; then
            for w in $(workspaces_with_windows_on "$mon"); do
                [ "$(workspace_monitor "$w")" = "$mon" ] || continue
                workspace_move_to_monitor "$w" "$phys" || true
            done
        fi
        remove_virtual_monitor || true
    fi

    if [ -n "$focus" ] && [ "$focus" != "$mon" ] && monitor_exists "$focus"; then
        focus_monitor "$focus" >/dev/null 2>&1 || true
    fi
    rm -f "$WS_STATE"
    WS_MON="$saved_mon"
}

create_virtual_monitor() {
    local out
    out=$(hyprctl output create headless "$WS_MON" 2>&1)
    case "${out,,}" in
        *ok*) ;;
        *) echo "virtual-output: $out" >&2; return 1 ;;
    esac
    for _ in $(seq 1 30); do
        monitor_exists "$WS_MON" && return 0
        sleep 0.1
    done
    return 1
}

notify_rec_done() {
    local file="$1" mode="$2" target="$3"
    command -v notify-send >/dev/null 2>&1 || return 0
    if [ "$mode" = "workspace" ]; then
        notify-send -a Panacea "Gravação concluída" "Workspace $target · $file" 2>/dev/null || true
    fi
}

# Доводка готового файла.
#
# Мессенджеры (Telegram и не только) считают mp4 БЕЗ звуковой дорожки не видео,
# а анимацией, и показывают его как GIF: без звука, без плеера, зациклено.
# Поэтому если писали без звука — подшиваем тишину. Видео не перекодируется
# (-c:v copy), это быстро и без потери качества.
#
# Заодно moov-атом уезжает в начало (+faststart): без этого превью в чатах и
# перемотка появляются только после полной загрузки файла.
finalize() {
    f="$1"
    [ -s "$f" ] || return 0
    command -v ffmpeg >/dev/null 2>&1 || return 0

    has_audio=""
    if command -v ffprobe >/dev/null 2>&1; then
        has_audio=$(ffprobe -v error -select_streams a -show_entries stream=index \
                            -of csv=p=0 "$f" 2>/dev/null | head -1)
    fi

    tmp="${f%.mp4}.tmp.mp4"
    if [ -n "$has_audio" ]; then
        ffmpeg -y -v error -i "$f" -c copy -movflags +faststart "$tmp" 2>/dev/null
    else
        ffmpeg -y -v error -i "$f" \
               -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=48000 \
               -shortest -c:v copy -c:a aac -b:a 96k \
               -movflags +faststart "$tmp" 2>/dev/null
    fi

    if [ -s "$tmp" ]; then mv -f "$tmp" "$f"; else rm -f "$tmp"; fi
}

WS_TRAP_ARMED=0
cleanup_on_exit() {
    [ "${WS_TRAP_ARMED:-0}" = "1" ] || return 0
    WS_TRAP_ARMED=0
    unload_modules "$MODULES"
    cleanup_virtual_workspace
    rm -f "$STATE"
}

do_start() {
    local FPS="${1:-60}" DIR="${2:-$HOME/Videos}" SYS="${3:-0}" MIC="${4:-0}"
    local MIC_DEV="${5:-}" OUTPUT="${6:-}" MODE="${7:-screen}" TARGET="${8:-}"
    local SYS_DEV AUDIO_DEV base m l1 l2 started attempt_msg
    local -a base_args

    case "$MODE" in
        ""|screen) MODE="screen" ;;
        workspace) ;;
        *) echo "bad-mode" >&2; exit 1 ;;
    esac

    if [ "$MODE" = "workspace" ]; then
        case "$TARGET" in
            ''|*[!0-9]*|0) echo "bad-workspace" >&2; exit 1 ;;
        esac
    fi

    WF_REC=$(find_recorder) || {
        echo "no-recorder" >&2
        command -v notify-send >/dev/null 2>&1 && notify-send -a Panacea \
            -u critical "Запись недоступна" "wf-recorder не установлен"
        exit 1
    }

    DIR="${DIR/#\~/$HOME}"
    mkdir -p "$DIR" || exit 1
    FILE="$DIR/panacea-$(date +%Y%m%d-%H%M%S).mp4"

    [ -z "$MIC_DEV" ] && MIC_DEV=$(default_mic)
    SYS_DEV=$(default_monitor)

    MODULES=""
    AUDIO_DEV=""

    if [ "$SYS" = "1" ] && [ "$MIC" = "1" ]; then
        # оба источника: сводим их в отдельный null-sink
        m=$(pactl load-module module-null-sink sink_name=panacea_mix \
                sink_properties=device.description=PanaceaMix 2>/dev/null) || m=""
        if [ -n "$m" ]; then
            MODULES="$m"
            l1=$(pactl load-module module-loopback source="$SYS_DEV" \
                    sink=panacea_mix latency_msec=40 2>/dev/null) && MODULES="$MODULES $l1"
            l2=$(pactl load-module module-loopback source="$MIC_DEV" \
                    sink=panacea_mix latency_msec=40 2>/dev/null) && MODULES="$MODULES $l2"
            AUDIO_DEV="panacea_mix.monitor"
        else
            # микшер не поднялся — пишем хотя бы систему
            AUDIO_DEV="$SYS_DEV"
        fi
    elif [ "$SYS" = "1" ]; then
        AUDIO_DEV="$SYS_DEV"
    elif [ "$MIC" = "1" ]; then
        AUDIO_DEV="$MIC_DEV"
    fi

    WORKSPACE=$(current_workspace)
    REC_MODE="$MODE"
    TARGET_WS=""

    if [ "$MODE" = "workspace" ]; then
        TARGET_WS="$TARGET"
        WS_TARGET="$TARGET"
        if ! workspace_exists "$TARGET_WS"; then
            unload_modules "$MODULES"
            echo "no-workspace" >&2
            command -v notify-send >/dev/null 2>&1 && notify-send -a Panacea \
                -u critical "Запись не началась" "Рабочий стол $TARGET_WS не найден"
            exit 1
        fi

        # Осиротевший выход от прошлого сбоя убираем до чтения состояния
        # текущего рабочего стола.
        cleanup_virtual_workspace
        WS_MON="WS_REC"

        WS_ORIG_MON=$(workspace_monitor "$TARGET_WS")
        if [ -z "$WS_ORIG_MON" ] || [ "$WS_ORIG_MON" = "$WS_MON" ]; then
            unload_modules "$MODULES"
            echo "bad-workspace-monitor" >&2
            exit 1
        fi
        WS_FOCUS_MON=$(focused_monitor_name)
        [ -n "$WS_FOCUS_MON" ] || WS_FOCUS_MON="$WS_ORIG_MON"

        WS_TRAP_ARMED=1
        trap cleanup_on_exit EXIT INT TERM

        if ! create_virtual_monitor; then
            WS_TRAP_ARMED=0
            trap - EXIT INT TERM
            unload_modules "$MODULES"
            cleanup_virtual_workspace
            echo "failed" >&2
            command -v notify-send >/dev/null 2>&1 && notify-send -a Panacea \
                -u critical "Запись не началась" "Не удалось создать виртуальный монитор"
            exit 1
        fi

        write_ws_state

        if ! workspace_move_to_monitor "$TARGET_WS" "$WS_MON"; then
            WS_TRAP_ARMED=0
            trap - EXIT INT TERM
            unload_modules "$MODULES"
            cleanup_virtual_workspace
            echo "failed" >&2
            command -v notify-send >/dev/null 2>&1 && notify-send -a Panacea \
                -u critical "Запись не началась" "Не удалось перенести рабочий стол"
            exit 1
        fi
        # Диспетчер мог вернуть ok, но проверяем фактическое состояние.
        local moved=0
        for _ in $(seq 1 20); do
            [ "$(workspace_monitor "$TARGET_WS")" = "$WS_MON" ] && { moved=1; break; }
            sleep 0.05
        done
        if [ "$moved" = 0 ]; then
            WS_TRAP_ARMED=0
            trap - EXIT INT TERM
            unload_modules "$MODULES"
            cleanup_virtual_workspace
            echo "failed" >&2
            exit 1
        fi

        # Если записали активный стол, Hyprland уводит фокус на WS_REC —
        # возвращаем фокус на физический монитор, чтобы человек не оказался
        # «на невидимом экране».
        if [ "$WS_FOCUS_MON" != "$WS_MON" ]; then
            focus_monitor "$WS_FOCUS_MON" || true
        fi

        # Пишем только виртуальный выход; выбор физического экрана игнорируем.
        OUTPUT="$WS_MON"
    fi

    base_args=(-f "$FILE" -r "$FPS")
    [ -n "$AUDIO_DEV" ] && base_args+=("--audio=$AUDIO_DEV")
    # Несколько экранов (ноутбук + HDMI-телевизор): без -o wf-recorder
    # спрашивает выбор в stdin, а мы запущены в фоне без ввода — он выходил
    # с «Failed to select output». Панель передаёт сюда выбранный экран.
    [ -n "$OUTPUT" ] && base_args+=(-o "$OUTPUT")

    # Запуск с проверкой, что процесс прожил полсекунды: wf-recorder при
    # отказе (нет нужного кодека, не тот пиксельный формат, не завёлся
    # захват) молча выходит сразу — и запись «нажимается впустую».
    attempt() {
        "$WF_REC" "${base_args[@]}" "$@" >"$STATE_DIR/record.log" 2>&1 &
        PID=$!
        sleep 0.5
        kill -0 "$PID" 2>/dev/null
    }

    # Есть ли кодировщик в той сборке ffmpeg, с которой линкован wf-recorder.
    have_enc() {
        command -v ffmpeg >/dev/null 2>&1 || return 1
        ffmpeg -hide_banner -encoders 2>/dev/null | grep -qw "$1"
    }

    # Перебор кодеков от лучшего к тому, что точно есть. libx264 (на Arch
    # приходит с ffmpeg) — предпочтительно; нет его или не с теми опциями —
    # берём следующий доступный, а в конце отдаём выбор самому wf-recorder.
    started=0
    if have_enc libx264; then
        attempt -c libx264 -p preset=veryfast -p crf=23 && started=1
        [ "$started" = 0 ] && { attempt -c libx264 && started=1; }
    fi
    if [ "$started" = 0 ] && have_enc libvpx-vp9; then
        attempt -c libvpx-vp9 && started=1
    fi
    if [ "$started" = 0 ] && have_enc libvpx; then
        attempt -c libvpx && started=1
    fi
    # Последняя попытка — кодек по умолчанию сборки wf-recorder.
    [ "$started" = 0 ] && { attempt && started=1; }

    if [ "$started" = 0 ]; then
        WS_TRAP_ARMED=0
        trap - EXIT INT TERM 2>/dev/null || true
        unload_modules "$MODULES"
        cleanup_virtual_workspace
        rm -f "$STATE"
        echo "failed" >&2
        tail -4 "$STATE_DIR/record.log" >&2
        # Показать реальную причину: панель — сама демон уведомлений, так
        # что видно и из quick settings, а не только на странице записи.
        err=$(tail -2 "$STATE_DIR/record.log" 2>/dev/null | tr '\n' ' ')
        command -v notify-send >/dev/null 2>&1 && \
            notify-send -a Panacea -u critical "Запись не началась" "$err"
        exit 1
    fi

    STARTED=$(date +%s)
    PAUSED_AT=""
    PAUSED_TOTAL=0
    write_state
    WS_TRAP_ARMED=0
    trap - EXIT INT TERM 2>/dev/null || true
    echo "$FILE"
}

case "$1" in
    start)
        if read_state; then echo "already" >&2; exit 1; fi
        if [ -f "$STATE" ]; then
            # Процесс умер сам: подчищаем модули, виртуальный выход и состояние.
            unload_modules "$MODULES"
            cleanup_virtual_workspace
            rm -f "$STATE"
        elif [ -f "$WS_STATE" ] || monitor_exists "$WS_MON"; then
            cleanup_virtual_workspace
        fi
        do_start "${2:-60}" "${3:-$HOME/Videos}" "${4:-0}" "${5:-0}" \
                 "${6:-}" "${7:-}" "${8:-screen}" "${9:-}"
        ;;

    workspace)
        if read_state; then echo "already" >&2; exit 1; fi
        [ -n "${2:-}" ] || { echo "bad-workspace" >&2; exit 1; }
        if [ -f "$STATE" ]; then
            unload_modules "$MODULES"
            cleanup_virtual_workspace
            rm -f "$STATE"
        elif [ -f "$WS_STATE" ] || monitor_exists "$WS_MON"; then
            cleanup_virtual_workspace
        fi
        do_start "${3:-60}" "${4:-$HOME/Videos}" "${5:-0}" "${6:-0}" \
                 "${7:-}" "" "workspace" "$2"
        ;;

    pause)
        read_state || { echo "idle" >&2; exit 1; }
        if [ -n "$PAUSED_AT" ]; then
            kill -CONT "$PID"
            PAUSED_TOTAL=$(( PAUSED_TOTAL + $(date +%s) - PAUSED_AT ))
            PAUSED_AT=""
        else
            kill -STOP "$PID"
            PAUSED_AT=$(date +%s)
        fi
        write_state
        ;;

    stop)
        if ! read_state; then
            if [ -f "$STATE" ] || [ -f "$WS_STATE" ] || monitor_exists "$WS_MON"; then
                unload_modules "$MODULES"
                local_file="$FILE"
                cleanup_virtual_workspace
                rm -f "$STATE"
                [ -n "$local_file" ] && finalize "$local_file"
                notify_rec_done "$local_file" "${REC_MODE:-}" "${TARGET_WS:-}"
                [ -n "$local_file" ] && echo "$local_file"
                exit 0
            fi
            echo "idle" >&2
            exit 1
        fi
        [ -n "$PAUSED_AT" ] && kill -CONT "$PID"
        kill -INT "$PID" 2>/dev/null
        # ждём, пока допишется контейнер: иначе файл окажется битым
        for _ in $(seq 1 50); do
            kill -0 "$PID" 2>/dev/null || break
            sleep 0.1
        done
        kill -0 "$PID" 2>/dev/null && kill -TERM "$PID" 2>/dev/null
        # Даём SIGTERM время закрыть контейнер до снятия виртуального выхода.
        for _ in $(seq 1 20); do
            kill -0 "$PID" 2>/dev/null || break
            sleep 0.1
        done
        kill -0 "$PID" 2>/dev/null && kill -KILL "$PID" 2>/dev/null
        unload_modules "$MODULES"
        cleanup_virtual_workspace
        rm -f "$STATE"
        finalize "$FILE"
        notify_rec_done "$FILE" "${REC_MODE:-}" "${TARGET_WS:-}"
        echo "$FILE"
        ;;

    status)
        if read_state; then
            if [ -n "$PAUSED_AT" ]; then
                echo "paused|$PID|$STARTED|$(( PAUSED_TOTAL + $(date +%s) - PAUSED_AT ))|$FILE|${WORKSPACE:-}|${REC_MODE:-}|${TARGET_WS:-}"
            else
                echo "rec|$PID|$STARTED|$PAUSED_TOTAL|$FILE|${WORKSPACE:-}|${REC_MODE:-}|${TARGET_WS:-}"
            fi
        else
            # процесс умер сам (например, кончилось место) — чистим за ним
            if [ -f "$STATE" ]; then
                # shellcheck disable=SC1090
                . "$STATE"
                unload_modules "$MODULES"
                rm -f "$STATE"
            fi
            if [ -f "$WS_STATE" ] || monitor_exists "$WS_MON"; then
                cleanup_virtual_workspace
            fi
            echo "idle"
        fi
        ;;

    mics)
        pactl -f json list sources 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for s in data:
    name = s.get("name", "")
    # мониторы выводов — это «звук системы», а не микрофоны
    if name.endswith(".monitor") or s.get("monitor_source_name"):
        continue
    if name.startswith("panacea_mix"):
        continue
    desc = (s.get("description") or name)
    print(f"{name}|{desc}")
'
        ;;

    *)
        echo "usage: record.sh start FPS DIR SYS MIC [MIC_DEV] [OUTPUT] [MODE] [TARGET] | workspace WS_ID FPS DIR SYS MIC [MIC_DEV] | pause | stop | status | mics" >&2
        exit 1
        ;;
esac
