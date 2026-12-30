#!/usr/bin/env bash
# Captura de tela do Panacea com os modos trazidos do GAAB-sRICE.
#
#   screenshot.sh                     abre a seleção com região, tela inteira,
#                                     anotação, leitura de QR e gravação
#   screenshot.sh --region            captura de região pelo fluxo anterior do Panacea
#   screenshot.sh --full [--edit]     tela inteira, opcionalmente aberta no Satty
#   screenshot.sh --geometry "X,Y WxH" [--edit]
#   screenshot.sh --geometry "X,Y WxH" --scan-qr
#   screenshot.sh --geometry "X,Y WxH" --record [--desk-vol N --desk-mute B --mic-vol N --mic-mute B --mic-dev NOME]
#   screenshot.sh --stop-record
#
# A imagem é recortada do quadro congelado que a seleção mostrou, como em
# shot.sh. Assim o arquivo sai igual ao quadro visto na hora da seleção.

export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

CFG="$HOME/.config/panacea"
SAVE_DIR="${XDG_PICTURES_DIR:-$HOME/Pictures}/Screenshots"
RECORD_DIR="${XDG_VIDEOS_DIR:-$HOME/Videos}/Recordings"
RUN_DIR="${XDG_RUNTIME_DIR:-/tmp}/panacea/screenshot"
CACHE_DIR="$HOME/.cache/panacea/screenshot"
STATE_DIR="$HOME/.local/state/panacea/screenshot"
FRAME="$RUN_DIR/frozen.ppm"
mkdir -p "$SAVE_DIR" "$RECORD_DIR" "$RUN_DIR" "$CACHE_DIR" "$STATE_DIR"

ipc() { qs -c "$CFG" ipc call pill "$@" >/dev/null 2>&1; }

EDIT_MODE=false
FULL_MODE=false
RECORD_MODE=false
SCAN_QR_MODE=false
REGION_MODE=false
STOP_MODE=false
GEOMETRY=""
DESK_VOL="1.0"
DESK_MUTE="false"
MIC_VOL="1.0"
MIC_MUTE="false"
MIC_DEVICE=""

while [[ "$#" -gt 0 ]]; do
    case $1 in
        --edit) EDIT_MODE=true; shift ;;
        --full) FULL_MODE=true; shift ;;
        --record) RECORD_MODE=true; shift ;;
        --scan-qr) SCAN_QR_MODE=true; shift ;;
        --region) REGION_MODE=true; shift ;;
        --stop-record) STOP_MODE=true; shift ;;
        --geometry) GEOMETRY="${2:-}"; shift 2 ;;
        --desk-vol) DESK_VOL="${2:-1}"; shift 2 ;;
        --desk-mute) DESK_MUTE="${2:-false}"; shift 2 ;;
        --mic-vol) MIC_VOL="${2:-1}"; shift 2 ;;
        --mic-mute) MIC_MUTE="${2:-false}"; shift 2 ;;
        --mic-dev) MIC_DEVICE="${2:-}"; shift 2 ;;
        *) shift ;;
    esac
done

recording_active() {
    [ -f "$CACHE_DIR/rec_pid" ] || return 1
    local pid
    pid=$(cat "$CACHE_DIR/rec_pid" 2>/dev/null)
    [ -n "$pid" ] && [ "$pid" != "0" ] && kill -0 "$pid" 2>/dev/null
}

stop_recording() {
    [ -f "$CACHE_DIR/processing.lock" ] && exit 0
    touch "$CACHE_DIR/processing.lock"
    local pid file
    pid=$(cat "$CACHE_DIR/rec_pid" 2>/dev/null)
    file=$(cat "$CACHE_DIR/final_file" 2>/dev/null)

    [ -n "$pid" ] && [ "$pid" != "0" ] && kill -SIGINT "$pid" 2>/dev/null
    local timeout=50
    while [ -n "$pid" ] && [ "$pid" != "0" ] && kill -0 "$pid" 2>/dev/null && [ $timeout -gt 0 ]; do
        sleep 0.1
        timeout=$((timeout - 1))
    done
    [ -n "$pid" ] && [ "$pid" != "0" ] && kill -0 "$pid" 2>/dev/null && kill -9 "$pid" 2>/dev/null

    if [ -f "$CACHE_DIR/pw_modules" ]; then
        while read -r mod_id; do
            [ -n "$mod_id" ] && pactl unload-module "$mod_id" 2>/dev/null
        done < "$CACHE_DIR/pw_modules"
        rm -f "$CACHE_DIR/pw_modules"
    fi

    if [ -n "$file" ] && [ -s "$file" ]; then
        notify-send -a "Panacea" -i "$file" "Gravação salva" "$(basename "$file") · $RECORD_DIR"
    else
        notify-send -a "Panacea" "Gravação" "Não foi possível salvar o vídeo."
    fi
    rm -f "$CACHE_DIR/processing.lock" "$CACHE_DIR/rec_pid" "$CACHE_DIR/final_file"
    ipc screenshotRecording stopped
}

if [ "$STOP_MODE" = true ] || { recording_active && [ "$SCAN_QR_MODE" = false ] && [ -z "$GEOMETRY" ] && [ "$FULL_MODE" = false ]; }; then
    if recording_active || [ -f "$CACHE_DIR/rec_pid" ]; then
        stop_recording
    fi
    exit 0
fi

if [ "$REGION_MODE" = true ]; then
    exec bash "$CFG/scripts/shot.sh"
fi

crop_frame() {
    local geom="$1" out="$2"
    if [ -s "$FRAME" ]; then
        python3 "$CFG/scripts/shotcrop.py" "$FRAME" "$geom" "$out"
    else
        grim -g "$geom" "$out"
    fi
}

full_geometry() {
    hyprctl monitors -j | python3 -c '
import json, sys
mons = json.load(sys.stdin)
x0 = min(m["x"] for m in mons)
y0 = min(m["y"] for m in mons)
x1 = max(m["x"] + m["width"] / m["scale"] for m in mons)
y1 = max(m["y"] + m["height"] / m["scale"] for m in mons)
print(f"{int(x0)},{int(y0)} {int(round(x1 - x0))}x{int(round(y1 - y0))}")
'
}

if [ "$SCAN_QR_MODE" = true ]; then
    RES_FILE="$RUN_DIR/qr_result"
    rm -f "$RES_FILE"
    if ! command -v zbarimg >/dev/null 2>&1; then
        echo "0,0,0,0|||ERROR: zbarimg is not installed." > "$RES_FILE"
        exit 1
    fi
    [ -n "$GEOMETRY" ] || GEOMETRY=$(full_geometry)
    TMP_IMG="$RUN_DIR/qr_temp_$$.png"
    if ! crop_frame "$GEOMETRY" "$TMP_IMG"; then
        echo "0,0,0,0|||ERROR: capture failed" > "$RES_FILE"
        exit 1
    fi
    XML_OUT=$(zbarimg --xml -q "$TMP_IMG" 2>/dev/null)
    rm -f "$TMP_IMG"
    if [ -z "$XML_OUT" ]; then
        echo "0,0,0,0|||NOT_FOUND" > "$RES_FILE"
        exit 0
    fi
    XML_OUT="$XML_OUT" python3 - > "$RES_FILE" <<'EOF'
import os, re, sys
import xml.etree.ElementTree as ET

raw = os.environ.get("XML_OUT", "")
try:
    clean = re.sub(r'\sxmlns="[^"]+"', '', raw)
    clean = re.sub(r"\sxmlns='[^']+'", '', clean)
    tree = ET.fromstring(clean)
    found = False
    for elem in tree.iter():
        if not elem.tag.endswith('symbol'):
            continue
        found = True
        data_text = ''
        min_x, min_y, max_x, max_y = float('inf'), float('inf'), -float('inf'), -float('inf')
        for child in elem:
            if child.tag.endswith('data'):
                data_text = child.text or ''
            elif child.tag.endswith('polygon'):
                for pair in child.get('points', '').replace('+', '').split(' '):
                    if ',' not in pair:
                        continue
                    try:
                        x, y = (int(v) for v in pair.split(','))
                    except ValueError:
                        continue
                    min_x, max_x = min(min_x, x), max(max_x, x)
                    min_y, max_y = min(min_y, y), max(max_y, y)
        if min_x == float('inf'):
            min_x = min_y = max_x = max_y = 0
        encoded = data_text.replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '')
        print(f"{int(min_x)},{int(min_y)},{int(max_x - min_x)},{int(max_y - min_y)}|||{encoded}")
    if not found:
        print("0,0,0,0|||NOT_FOUND")
except Exception as exc:
    print(f"0,0,0,0|||ERROR: {exc}")
EOF
    exit 0
fi

time=$(date +'%Y-%m-%d-%H%M%S')
FILENAME="$SAVE_DIR/Screenshot_$time.png"
VID_FILENAME="$RECORD_DIR/Recording_$time.mp4"

if [ "$FULL_MODE" = true ] && [ -z "$GEOMETRY" ]; then
    GEOMETRY=$(full_geometry)
    if [ ! -s "$FRAME" ]; then
        grim -t ppm "$FRAME" 2>/dev/null || true
    fi
fi

if [ -n "$GEOMETRY" ]; then
    if [ "$RECORD_MODE" = true ]; then
        if recording_active; then
            stop_recording
            exit 0
        fi
        if [ "$(bash "$CFG/scripts/record.sh" status 2>/dev/null | cut -d'|' -f1)" != "idle" ]; then
            notify-send -a "Panacea" "Gravação" "A gravação do Panacea já está em andamento."
            exit 1
        fi

        : > "$CACHE_DIR/pw_modules"
        GSR_ARGS=(-c mp4 -f 60 -ac aac -cursor yes)

        read -r pos size <<< "$GEOMETRY"
        full=$(full_geometry)
        if [ "$GEOMETRY" = "$full" ]; then
            mon=$(hyprctl monitors -j | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["name"])')
            GSR_ARGS+=(-w "$mon")
        else
            gx=${pos%,*}; gy=${pos#*,}
            gw=${size%x*}; gh=${size#*x}
            GSR_ARGS+=(-w region -region "${gw}x${gh}+${gx}+${gy}")
        fi

        AUDIO_MIX=""
        DESK_SINK=$(pactl get-default-sink 2>/dev/null)
        [ -n "$DESK_SINK" ] && DESK_DEV="${DESK_SINK}.monitor" || DESK_DEV=""
        if [ "$MIC_DEVICE" != "" ] && [ "$MIC_DEVICE" != "null" ]; then
            MIC_DEV="$MIC_DEVICE"
        else
            MIC_DEV=$(pactl get-default-source 2>/dev/null)
        fi

        if [ "$DESK_MUTE" != "true" ] && [ -n "$DESK_DEV" ]; then
            D_SINK_ID=$(pactl load-module module-null-sink sink_name=panacea_virt_desk sink_properties=device.description="Panacea_Virtual_Desk" 2>/dev/null)
            D_LOOP_ID=$(pactl load-module module-loopback source="$DESK_DEV" sink=panacea_virt_desk 2>/dev/null)
            D_VOL_INT=$(awk "BEGIN {print int(${DESK_VOL//,/.} * 65536)}")
            pactl set-sink-volume panacea_virt_desk "$D_VOL_INT" 2>/dev/null
            [ -n "$D_SINK_ID" ] && echo "$D_SINK_ID" >> "$CACHE_DIR/pw_modules"
            [ -n "$D_LOOP_ID" ] && echo "$D_LOOP_ID" >> "$CACHE_DIR/pw_modules"
            [ -n "$D_SINK_ID" ] && AUDIO_MIX="${AUDIO_MIX}panacea_virt_desk.monitor|"
        fi

        if [ "$MIC_MUTE" != "true" ] && [ -n "$MIC_DEV" ]; then
            M_SINK_ID=$(pactl load-module module-null-sink sink_name=panacea_virt_mic sink_properties=device.description="Panacea_Virtual_Mic" 2>/dev/null)
            M_LOOP_ID=$(pactl load-module module-loopback source="$MIC_DEV" sink=panacea_virt_mic 2>/dev/null)
            M_VOL_INT=$(awk "BEGIN {print int(${MIC_VOL//,/.} * 65536)}")
            pactl set-sink-volume panacea_virt_mic "$M_VOL_INT" 2>/dev/null
            [ -n "$M_SINK_ID" ] && echo "$M_SINK_ID" >> "$CACHE_DIR/pw_modules"
            [ -n "$M_LOOP_ID" ] && echo "$M_LOOP_ID" >> "$CACHE_DIR/pw_modules"
            [ -n "$M_SINK_ID" ] && AUDIO_MIX="${AUDIO_MIX}panacea_virt_mic.monitor|"
        fi

        AUDIO_MIX=${AUDIO_MIX%|}
        [ -n "$AUDIO_MIX" ] && GSR_ARGS+=(-a "$AUDIO_MIX")

        ipc unfreeze
        rm -f "$FRAME"
        gpu-screen-recorder "${GSR_ARGS[@]}" -o "$VID_FILENAME" >"$RUN_DIR/record.log" 2>&1 &
        REC_PID=$!
        echo "$REC_PID" > "$CACHE_DIR/rec_pid"
        echo "$VID_FILENAME" > "$CACHE_DIR/final_file"
        sleep 0.6
        if ! kill -0 "$REC_PID" 2>/dev/null; then
            rm -f "$CACHE_DIR/rec_pid" "$CACHE_DIR/final_file"
            while read -r mod_id; do
                [ -n "$mod_id" ] && pactl unload-module "$mod_id" 2>/dev/null
            done < "$CACHE_DIR/pw_modules"
            notify-send -a "Panacea" -u critical "Gravação" "O gpu-screen-recorder não iniciou. Veja $RUN_DIR/record.log"
            exit 1
        fi
        ipc screenshotRecording started
        notify-send -a "Panacea" "Gravação iniciada" "Use o atalho de captura novamente para parar."
        exit 0
    fi

    if ! crop_frame "$GEOMETRY" "$FILENAME"; then
        ipc unfreeze
        notify-send -a "Panacea" -u critical "Captura" "Não foi possível salvar a imagem."
        exit 1
    fi
    ipc unfreeze
    rm -f "$FRAME"

    if [ "$EDIT_MODE" = true ]; then
        if command -v satty >/dev/null 2>&1; then
            GSK_RENDERER=gl satty --filename "$FILENAME" --output-filename "$FILENAME" --init-tool brush --copy-command wl-copy
            wl-copy -t image/png < "$FILENAME"
        else
            notify-send -a "Panacea" "Captura" "O Satty não está instalado. A imagem foi salva sem anotação."
            wl-copy -t image/png < "$FILENAME"
        fi
    else
        wl-copy -t image/png < "$FILENAME"
    fi

    if [ -s "$FILENAME" ]; then
        ipc shotCopied "$FILENAME"
    fi
    exit 0
fi

# Abre a seleção sobre o quadro congelado.
rm -f "$FRAME" "$RUN_DIR/qr_result"
if ! grim -t ppm "$FRAME" 2>/dev/null; then
    notify-send -a "Panacea" -u critical "Captura" "Não foi possível capturar a tela."
    exit 1
fi

if command -v pactl >/dev/null 2>&1; then
    QS_MIC_LIST=$(pactl list sources short 2>/dev/null | awk '{print $2}' | grep -v '\.monitor$' | while IFS= read -r name; do
        desc=$(pactl list sources 2>/dev/null | awk -v n="$name" '/Name:/ { found = ($2 == n) } found && /Description:/ { sub(/^[[:space:]]*Description:[[:space:]]*/, ""); print; exit }')
        printf '%s|%s\n' "$name" "${desc:-$name}"
    done)
    export QS_MIC_LIST
fi

PREFS="$STATE_DIR/audio_prefs"
if [ -f "$PREFS" ]; then
    IFS=',' read -r QS_DESK_VOL QS_DESK_MUTE QS_MIC_VOL QS_MIC_MUTE QS_MIC_DEV < "$PREFS"
fi

ipc screenshotOpen "$FRAME" "${EDIT_MODE}"
