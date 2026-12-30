#!/usr/bin/env bash
# Backend do gerenciador de wallpapers, adaptado do GAAB-sRICE.
#
#   list                         JSON dos wallpapers locais, incluindo vídeos
#   search-list                  JSON das miniaturas da busca online
#   search-status                running | paused | done | stopped | idle
#   prep                         gera miniaturas e marcadores de cor em segundo plano
#   search <consulta>            inicia uma busca no DuckDuckGo
#   search-control run|pause|stop
#   apply <caminho> [monitores]  aplica uma imagem ou um vídeo local
#   apply-search <arquivo> [monitores]
#                                baixa o resultado online, se preciso, e aplica
#   monitors                     JSON dos monitores do Hyprland
#
# A aplicação continua usando o hyprpaper e o mpvpaper do Panacea, que gravam
# a escolha em ~/.config/hypr/wallpaper.conf. O Matugen do GAAB-sRICE não é
# executado: ele reescreve as cores do Kitty e a paleta do Panacea é fixa.

set -u

HOME_DIR="$HOME"
SCRIPT_DIR="$(dirname "$(realpath "$0")")"
WALL_DIR="$HOME_DIR/.config/hypr/wallpaper"
LIVE_DIR="$WALL_DIR/live"
STATE="$HOME_DIR/.config/hypr/wallpaper.conf"
LIB_FILE="$WALL_DIR/library.path"
GAAB_DIR="${WALLPAPER_DIR:-$HOME_DIR/Pictures/Wallpapers}"
SWITCH="$HOME_DIR/.config/hypr/scripts/switch_theme.sh"
LIVE="$HOME_DIR/.config/hypr/scripts/live_wallpaper.sh"

CACHE="${XDG_CACHE_HOME:-$HOME_DIR/.cache}/panacea/wallpaper_picker"
THUMBS="$CACHE/thumbs"
COLORS="$CACHE/colors_markers"
SEARCH_DIR="$CACHE/search_thumbs"
MAP_FILE="$CACHE/search_map.txt"
RUN="${XDG_RUNTIME_DIR:-/tmp}/panacea/wallpaper_picker"
CONTROL="$RUN/ddg_search_control"
PID_FILE="$RUN/ddg_search.pid"
PREP_LOCK="$RUN/prep.lock"

export WP_CACHE="$CACHE" WP_RUN="$RUN"
mkdir -p "$CACHE" "$THUMBS" "$COLORS" "$SEARCH_DIR" "$RUN" "$GAAB_DIR"

library_path() {
    [ -f "$LIB_FILE" ] || return 0
    local p
    p=$(head -n1 "$LIB_FILE" 2>/dev/null | sed 's/^ *//; s/ *$//')
    p="${p/#\~/$HOME_DIR}"
    [ -n "$p" ] && [ -d "$p" ] && printf '%s\n' "$p"
}

list_json() {
    local mode="$1"
    local lib
    lib=$(library_path)
    MODE="$mode" WALL_DIR="$WALL_DIR" LIVE_DIR="$LIVE_DIR" STATE="$STATE" \
    GAAB_DIR="$GAAB_DIR" LIB_DIR="$lib" THUMBS="$THUMBS" COLORS="$COLORS" \
    SEARCH_DIR="$SEARCH_DIR" python3 - <<'PY'
import hashlib
import json
import os

mode = os.environ["MODE"]
wall = os.environ["WALL_DIR"]
live = os.environ["LIVE_DIR"]
state = os.environ["STATE"]
thumbs = os.environ["THUMBS"]
colors = os.environ["COLORS"]
search = os.environ["SEARCH_DIR"]
custom = os.path.join(wall, "custom")

images = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
videos = {".mp4", ".mkv", ".mov", ".webm"}

def state_value(key):
    try:
        with open(state) as f:
            for line in f:
                if line.startswith("$" + key):
                    value = line.split("=", 1)[1].strip()
                    return os.path.expanduser(value)
    except OSError:
        pass
    return ""

current = state_value("wallpaper")
current_live = state_value("live")
if current_live and not os.path.isfile(current_live):
    current_live = ""

def canon(path):
    return os.path.realpath(path)

def thumb_path(path):
    ident = hashlib.md5(canon(path).encode()).hexdigest()[:16]
    return os.path.join(thumbs, ident + ".jpg")

def bucket(hex_color):
    h = (hex_color or "").strip().replace("#", "")
    if len(h) > 6:
        h = h[:6]
    if len(h) != 6:
        return "Monochrome"
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return "Monochrome"
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    hue = 0.0
    sat = 0 if mx == 0 else d / mx
    if mx != mn:
        if mx == r:
            hue = (g - b) / d + (6 if g < b else 0)
        elif mx == g:
            hue = (b - r) / d + 2
        else:
            hue = (r - g) / d + 4
        hue /= 6
    hue *= 360
    if sat < 0.05 or mx < 0.08:
        return "Monochrome"
    if hue >= 345 or hue < 15:
        return "Red"
    if 15 <= hue < 45:
        return "Orange"
    if 45 <= hue < 75:
        return "Yellow"
    if 75 <= hue < 165:
        return "Green"
    if 165 <= hue < 260:
        return "Blue"
    if 260 <= hue < 315:
        return "Purple"
    if 315 <= hue < 345:
        return "Pink"
    return "Monochrome"

markers = {}
if os.path.isdir(colors):
    for name in os.listdir(colors):
        idx = name.rfind("_HEX_")
        if idx > 0:
            markers[name[:idx]] = name[idx + 5:]

def color_of(thumb_key, has_marker_required=True):
    value = markers.get(thumb_key)
    if value is None:
        return "Monochrome"
    return bucket(value)

def files_in(directory, depth, extensions):
    found = []
    if not directory or not os.path.isdir(directory):
        return found
    base_depth = directory.rstrip("/").count(os.sep)
    for root, dirs, names in os.walk(directory):
        level = root.rstrip("/").count(os.sep) - base_depth
        if level >= depth - 1:
            dirs[:] = []
        dirs[:] = [d for d in dirs if not (directory == wall and os.path.join(root, d) == live)]
        for name in names:
            path = os.path.join(root, name)
            if not os.path.isfile(path):
                continue
            if os.path.splitext(name)[1].lower() in extensions:
                found.append(path)
    return sorted(found, key=lambda p: os.path.basename(p).lower())

rows = []
seen = set()

def add(path, kind, origin, own=False, display_name=None):
    key = canon(path)
    if key in seen:
        return
    seen.add(key)
    base = os.path.basename(path)
    name = display_name or os.path.splitext(base)[0]
    thumb = thumb_path(path)
    if kind == "video" and origin == "live":
        panacea_poster = os.path.join(
            os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
            "panacea", "thumbs", os.path.splitext(base)[0] + ".jpg")
        if os.path.isfile(panacea_poster) and os.path.getmtime(panacea_poster) >= os.path.getmtime(path):
            thumb = panacea_poster
    if not (os.path.isfile(thumb) and os.path.getmtime(thumb) >= os.path.getmtime(path)):
        thumb = path if kind == "image" else ""
    if kind == "video":
        active = bool(current_live) and canon(current_live) == key
    else:
        active = not current_live and bool(current) and canon(current) == key
    thumb_key = os.path.basename(thumb_path(path))
    if kind == "video":
        thumb_key = "000_" + thumb_key
    rows.append({
        "wName": name,
        "wThumb": thumb,
        "wActive": active,
        "wOwn": own,
        "wPath": path,
        "wKind": kind,
        "wColor": color_of(thumb_key),
        "wOrigin": origin,
        "wFile": base,
        "wDownloaded": True,
    })

if mode == "search":
    downloaded = set()
    if os.path.isdir(os.environ["GAAB_DIR"]):
        downloaded = set(os.listdir(os.environ["GAAB_DIR"]))
    if os.path.isdir(search):
        for base in sorted(os.listdir(search)):
            path = os.path.join(search, base)
            if not os.path.isfile(path) or base.endswith(".tmp"):
                continue
            if os.path.splitext(base)[1].lower() not in images:
                continue
            rows.append({
                "wName": os.path.splitext(base)[0],
                "wThumb": path,
                "wActive": False,
                "wOwn": False,
                "wPath": path,
                "wKind": "image",
                "wColor": color_of(base),
                "wOrigin": "search",
                "wFile": base,
                "wDownloaded": base in downloaded,
            })
else:
    for path in files_in(wall, 2, images):
        add(path, "image", "panacea", own=canon(path).startswith(canon(custom) + os.sep))
    lib = os.environ.get("LIB_DIR", "")
    for path in files_in(lib, 1, images | videos):
        add(path, "video" if os.path.splitext(path)[1].lower() in videos else "image", "library")
    for path in files_in(os.environ["GAAB_DIR"], 1, images | videos):
        add(path, "video" if os.path.splitext(path)[1].lower() in videos else "image", "gaab")
    for path in files_in(live, 1, videos):
        add(path, "video", "live", own=True)

print(json.dumps(rows, ensure_ascii=False))
PY
}

prep() {
    mkdir -p "$THUMBS" "$COLORS"
    (
        if [ -f "$PREP_LOCK" ] && kill -0 "$(cat "$PREP_LOCK" 2>/dev/null)" 2>/dev/null; then
            exit 0
        fi
        echo "$BASHPID" > "$PREP_LOCK"
        trap 'rm -f "$PREP_LOCK"' EXIT
        export MAGICK_THREAD_LIMIT=1
        list_json local > "$CACHE/local_list.json"
        MODE=search list_json search > "$CACHE/search_list.json"
        THUMBS="$THUMBS" COLORS="$COLORS" CACHE="$CACHE" SEARCH_DIR="$SEARCH_DIR" python3 - <<'PY'
import hashlib
import json
import os
import subprocess

thumbs = os.environ["THUMBS"]
colors = os.environ["COLORS"]
cache = os.environ["CACHE"]
search_dir = os.environ["SEARCH_DIR"]
videos = {".mp4", ".mkv", ".mov", ".webm"}

def ident(path):
    return hashlib.md5(os.path.realpath(path).encode()).hexdigest()[:16]

def make_thumb(src, dst, video):
    if os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return True
    tmp = dst + ".tmp.jpg"
    if video:
        duration = 0.0
        try:
            out = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=nw=1:nk=1", src],
                capture_output=True, text=True, timeout=20)
            duration = float(out.stdout.strip() or 0)
        except Exception:
            duration = 0.0
        pos = duration / 2 if duration > 2 else 0
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{pos:.1f}", "-i", src,
               "-frames:v", "1", "-vf", "scale=1100:-1", "-q:v", "5", tmp]
    else:
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", src,
               "-frames:v", "1", "-vf", "scale=1100:-1", "-q:v", "5", tmp]
    try:
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=60)
    except Exception:
        return False
    if result.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
        os.replace(tmp, dst)
        return True
    try:
        os.remove(tmp)
    except OSError:
        pass
    return False

def dominant(src, marker_name):
    prefix = os.path.join(colors, marker_name + "_HEX_")
    if any(name.startswith(marker_name + "_HEX_") for name in os.listdir(colors)):
        return
    tool = "magick" if subprocess.run(["sh", "-c", "command -v magick"],
                                      stdout=subprocess.DEVNULL).returncode == 0 else "convert"
    try:
        out = subprocess.run(
            [tool, src + "[0]", "-modulate", "100,200", "-resize", "1x1^",
             "-gravity", "center", "-extent", "1x1", "-depth", "8",
             "-format", "%[hex:p{0,0}]", "info:-"],
            capture_output=True, text=True, timeout=30)
    except Exception:
        return
    import re
    match = re.search(r"[0-9A-Fa-f]{6}", out.stdout or "")
    if match:
        open(prefix + match.group(0).upper(), "a").close()

items = []
for filename in ("local_list.json", "search_list.json"):
    try:
        with open(os.path.join(cache, filename)) as f:
            items.extend(json.load(f))
    except (OSError, ValueError):
        pass

for item in items:
    path = item["wPath"]
    if not os.path.isfile(path):
        continue
    if item.get("wOrigin") == "search":
        dominant(path, os.path.basename(path))
        continue
    video = os.path.splitext(path)[1].lower() in videos
    dst = os.path.join(thumbs, ident(path) + ".jpg")
    if make_thumb(path, dst, video):
        marker = os.path.basename(dst)
        if video:
            marker = "000_" + marker
        dominant(dst, marker)
PY
    ) </dev/null >/dev/null 2>&1 &
}

stop_search_process() {
    echo stop > "$CONTROL"
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || true)
        if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
            # O processo foi iniciado com setsid, então o PID é o grupo.
            kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
        fi
        rm -f "$PID_FILE"
    fi
}

start_search() {
    local query="$1"
    [ -n "${query// /}" ] || { echo "empty query" >&2; exit 1; }
    stop_search_process
    sleep 0.2
    rm -f "$SEARCH_DIR"/* "$MAP_FILE"
    echo run > "$CONTROL"
    echo running > "$CACHE/search_status"
    setsid bash "$SCRIPT_DIR/wallpaper/ddg_search.sh" "$query" </dev/null >/dev/null 2>&1 &
    echo $! > "$PID_FILE"
}

search_control() {
    case "$1" in
        run)
            echo run > "$CONTROL"
            echo running > "$CACHE/search_status"
            ;;
        pause)
            echo pause > "$CONTROL"
            echo paused > "$CACHE/search_status"
            ;;
        stop)
            stop_search_process
            echo stopped > "$CACHE/search_status"
            ;;
        *)
            echo "usage: search-control run|pause|stop" >&2
            exit 1
            ;;
    esac
}

search_status() {
    local status="idle"
    [ -f "$CACHE/search_status" ] && status=$(cat "$CACHE/search_status")
    if [ "$status" = "running" ] && [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || true)
        if [[ "$pid" =~ ^[0-9]+$ ]] && ! kill -0 "$pid" 2>/dev/null; then
            status="done"
        fi
    fi
    local control
    control=""
    if [ -f "$CONTROL" ]; then
        control=$(tr -d '[:space:]' < "$CONTROL")
    fi
    if [ "$control" = "pause" ] && [ "$status" = "running" ]; then
        status="paused"
    fi
    printf '%s\n' "$status"
}

monitor_names() {
    hyprctl monitors -j 2>/dev/null | jq -r '.[].name'
}

is_video() {
    case "${1,,}" in
        *.mp4|*.mkv|*.mov|*.webm) return 0 ;;
        *) return 1 ;;
    esac
}

save_state_image() {
    local path="$1"
    {
        printf '# Arquivo criado automaticamente ao trocar o wallpaper.\n'
        printf '# O Hyprland não inclui este arquivo.\n'
        printf '$wallpaper = %s\n' "$path"
    } > "$STATE"
}

apply_image_monitors() {
    local path="$1" outputs="$2"
    if [ "$outputs" = "all" ] || [ -z "$outputs" ]; then
        "$SWITCH" "$path"
        return
    fi

    pkill -x mpvpaper >/dev/null 2>&1 || true
    save_state_image "$path"

    local conf="$HOME_DIR/.config/hypr/hyprpaper.conf"
    OUTPUTS="$outputs" NEW_PATH="$path" CONF="$conf" STATE_PATH="$path" python3 - <<'PY'
import json
import os
import re
import subprocess

conf = os.environ["CONF"]
new_path = os.environ["NEW_PATH"]
selected = [x for x in os.environ["OUTPUTS"].split(",") if x]

try:
    monitors = [m["name"] for m in json.loads(subprocess.check_output(
        ["hyprctl", "monitors", "-j"], text=True))]
except Exception:
    monitors = list(selected)

text = ""
try:
    text = open(conf).read()
except OSError:
    pass

blocks = []
for match in re.finditer(r"wallpaper\s*\{(.*?)\}", text, re.S):
    body = match.group(1)
    mon = re.search(r"^\s*monitor\s*=\s*(.*)$", body, re.M)
    path = re.search(r"^\s*path\s*=\s*(.*)$", body, re.M)
    blocks.append(((mon.group(1).strip() if mon else ""),
                   (path.group(1).strip() if path else "")))

fallback = ""
specific = {}
for mon, path in blocks:
    if mon:
        specific[mon] = path
    elif path:
        fallback = path

if not fallback:
    fallback = new_path

lines = []
for mon in monitors:
    if mon in selected:
        path = new_path
    else:
        path = specific.get(mon, fallback)
    lines += ["wallpaper {", f"    monitor = {mon}", f"    path = {path}",
              "    fit_mode = cover", "}"]
lines += ["wallpaper {", "    monitor =", f"    path = {fallback}",
          "    fit_mode = cover", "}", "splash = false", "ipc = on", ""]
with open(conf, "w") as f:
    f.write("\n".join(lines))
PY

    pkill -x hyprpaper >/dev/null 2>&1 || true
    sleep 0.2
    setsid hyprpaper >/dev/null 2>&1 &
    sleep 0.45
    pgrep -x hyprpaper >/dev/null 2>&1
}

apply_video() {
    local path="$1" outputs="$2"
    if [ "$outputs" = "all" ] || [ -z "$outputs" ]; then
        "$LIVE" set "$path"
        return
    fi

    local still
    still=$(grep -m1 '^\$wallpaper' "$STATE" 2>/dev/null | cut -d= -f2- | sed 's/^ *//; s/ *$//')
    pkill -x mpvpaper >/dev/null 2>&1 || true
    local opts="loop-file=inf keep-open=yes no-audio hwdec=auto-safe vo=gpu"
    local IFS=,
    local mon
    for mon in $outputs; do
        [ -n "$mon" ] || continue
        mpvpaper -f -p -l background -o "$opts" "$mon" "$path" >/dev/null 2>&1
    done
    {
        printf '# Arquivo criado automaticamente ao trocar o wallpaper.\n'
        printf '# O Hyprland não inclui este arquivo.\n'
        printf '$wallpaper = %s\n' "$still"
        printf '$live = %s\n' "$path"
    } > "$STATE"
}

apply_local() {
    local path="$1" outputs="${2:-all}"
    path="${path/#\~/$HOME_DIR}"
    [ -f "$path" ] || { echo "wallpaper not found: $path" >&2; exit 1; }
    [ "$outputs" = "none" ] && { echo "no monitor selected" >&2; exit 1; }
    if is_video "$path"; then
        apply_video "$path" "$outputs"
    else
        apply_image_monitors "$path" "$outputs"
    fi
    mkdir -p "$CACHE"
    if is_video "$path"; then
        local poster
        poster="$THUMBS/$(python3 -c 'import hashlib,os,sys; print(hashlib.md5(os.path.realpath(sys.argv[1]).encode()).hexdigest()[:16])' "$path").jpg"
        [ -f "$poster" ] && cp -f "$poster" "$CACHE/current_wallpaper.png" || true
    else
        cp -f "$path" "$CACHE/current_wallpaper.png" || true
    fi
}

apply_search() {
    local name="$1" outputs="${2:-all}"
    name=$(basename "$name")
    [[ "$name" =~ ^ddg_[0-9A-Za-z._-]+$ ]] || { echo "invalid search result" >&2; exit 1; }
    local dest="$GAAB_DIR/$name"
    local thumb="$SEARCH_DIR/$name"

    if [ ! -s "$dest" ]; then
        local url
        url=$(awk -F'|' -v fname="$name" '$1 == fname { sub(/^[^|]*\|/, ""); print; exit }' "$MAP_FILE" 2>/dev/null)
        [ -n "$url" ] || { echo "download URL not found for $name" >&2; exit 1; }
        local tmp="$dest.tmp"
        rm -f "$tmp"
        if ! curl -fsSL -m 60 -A "Mozilla/5.0" "$url" -o "$tmp"; then
            rm -f "$tmp"
            echo "download failed: $name" >&2
            exit 1
        fi
        local mime
        mime=$(file -b --mime-type "$tmp")
        if [[ ! "$mime" =~ ^image/ ]]; then
            rm -f "$tmp"
            echo "downloaded file is not an image: $mime" >&2
            exit 1
        fi
        if [ "$mime" = "image/webp" ]; then
            if ! magick "$tmp" "$dest"; then
                rm -f "$tmp"
                echo "webp conversion failed" >&2
                exit 1
            fi
            rm -f "$tmp"
        else
            mv "$tmp" "$dest"
        fi
    fi

    if [ -f "$thumb" ]; then
        local id
        id=$(python3 -c 'import hashlib,os,sys; print(hashlib.md5(os.path.realpath(sys.argv[1]).encode()).hexdigest()[:16])' "$dest")
        if command -v magick >/dev/null 2>&1; then
            magick "$dest" -resize 1100x -quality 80 "$THUMBS/$id.jpg" 2>/dev/null || cp -f "$thumb" "$THUMBS/$id.jpg"
        else
            cp -f "$thumb" "$THUMBS/$id.jpg"
        fi
    fi

    apply_local "$dest" "$outputs"
    printf '%s\n' "$dest"
}

case "${1:-}" in
    list)
        list_json local
        ;;
    search-list)
        list_json search
        ;;
    search-status)
        search_status
        ;;
    prep)
        prep
        ;;
    search)
        start_search "${2:-}"
        ;;
    search-control)
        search_control "${2:-}"
        ;;
    apply)
        apply_local "${2:-}" "${3:-all}"
        ;;
    apply-search)
        apply_search "${2:-}" "${3:-all}"
        ;;
    monitors)
        hyprctl monitors -j 2>/dev/null | jq -c '[.[].name]'
        ;;
    *)
        echo "usage: wallpaper_manager.sh list | search-list | search-status | prep | search <query> | search-control run|pause|stop | apply <path> [monitors] | apply-search <file> [monitors] | monitors" >&2
        exit 1
        ;;
esac
