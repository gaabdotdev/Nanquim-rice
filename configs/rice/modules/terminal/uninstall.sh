#!/usr/bin/env bash
# RICE — desinstalação do módulo de terminal.
#
# Remove somente o que o instalador do módulo registrou como criado por ele.
# Arquivos que existiam antes são restaurados a partir da cópia original.
# Arquivos modificados pelo usuário depois da instalação são preservados.
# Pacotes do sistema não são removidos.
#
# Uso:
#   ./uninstall.sh
#   ./uninstall.sh --dry-run
#   ./uninstall.sh --help

set -Eeuo pipefail

MODULE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}/rice-terminal"
ORIGINAL_ROOT="$STATE_HOME/original"
FILE_RECORD="$STATE_HOME/installed-files.tsv"
LOG_FILE="$STATE_HOME/uninstall.log"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
RUNTIME_COPY="$DATA_HOME/rice-terminal"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/rice-terminal"

DRY_RUN=0
REMOVED=0
PRESERVED=0

BLOCK_BEGIN="# >>> rice-terminal >>>"
BLOCK_END="# <<< rice-terminal <<<"

usage() {
    cat <<'EOF'
RICE — desinstalação do módulo de terminal

Uso:
  ./uninstall.sh
  ./uninstall.sh --dry-run
  ./uninstall.sh --help

Remove os arquivos e blocos registrados pelo instalador em
~/.local/state/rice-terminal/installed-files.tsv.

Arquivos que existiam antes do módulo são restaurados a partir de
~/.local/state/rice-terminal/original/.
Arquivos alterados pelo usuário depois da instalação são mantidos.
Os backups e o registro de instalação são mantidos.
Pacotes instalados pelo APT não são removidos.
Para remover pacotes opcionais instalados pelo módulo:
  ./install.sh --uninstall-optional
EOF
}

log() {
    printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" "$2"
    if [[ "$DRY_RUN" -eq 0 && -d "$STATE_HOME" ]]; then
        printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" "$2" >>"$LOG_FILE"
    fi
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --dry-run) DRY_RUN=1 ;;
        *)
            printf 'uninstall.sh: argumento desconhecido: %s\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
    shift
done

path_checksum() {
    local path="$1"
    if [[ -L "$path" ]]; then
        printf 'link:%s' "$(readlink -- "$path")" | sha256sum | awk '{print $1}'
    elif [[ -f "$path" ]]; then
        sha256sum -- "$path" | awk '{print $1}'
    else
        printf 'missing'
    fi
}

relative_key() {
    local path="$1"
    if [[ "$path" == "$HOME/"* ]]; then
        printf '%s' "${path#"$HOME"/}"
    else
        printf '%s' "${path#/}"
    fi
}

original_state() {
    local destination="$1"
    [[ -f "$ORIGINAL_ROOT/entries.tsv" ]] || return 1
    awk -F '\t' -v dest="$destination" '$1 == dest { print $3; found = 1; exit } END { if (!found) exit 1 }' "$ORIGINAL_ROOT/entries.tsv"
}

block_checksum() {
    local file="$1"
    awk -v begin="$BLOCK_BEGIN" -v end="$BLOCK_END" '
        $0 == begin { inside = 1 }
        inside { print }
        inside && $0 == end { inside = 0 }
    ' "$file" | sha256sum | awk '{print $1}'
}

remove_block() {
    local file="$1"
    local recorded="$2"
    local previous="$3"

    if [[ ! -f "$file" ]]; then
        log OK "Bloco já ausente: $file"
        return 0
    fi
    if ! grep -Fxq -- "$BLOCK_BEGIN" "$file"; then
        log OK "Bloco rice-terminal não está presente em: $file"
        return 0
    fi
    if [[ "$(block_checksum "$file")" != "$recorded" ]]; then
        log AVISO "Bloco preservado porque foi modificado depois da instalação: $file"
        PRESERVED=$((PRESERVED + 1))
        return 0
    fi

    local temporary
    temporary="$(mktemp)"
    # O instalador acrescenta uma linha em branco antes do bloco quando o
    # arquivo já tem conteúdo. Essa linha é removida junto com o bloco.
    awk -v begin="$BLOCK_BEGIN" -v end="$BLOCK_END" '
        { lines[NR] = $0 }
        END {
            for (i = 1; i <= NR; i++) {
                if (lines[i] == begin) {
                    if (i > 1 && lines[i - 1] == "" && kept > 0 && output[kept] == "") {
                        kept--
                    }
                    inside = 1
                    continue
                }
                if (inside && lines[i] == end) { inside = 0; continue }
                if (!inside) { output[++kept] = lines[i] }
            }
            for (i = 1; i <= kept; i++) print output[i]
        }
    ' "$file" >"$temporary"

    local original="$ORIGINAL_ROOT/files/$(relative_key "$file")"
    if [[ -f "$original" ]] && python3 - "$temporary" "$original" <<'PY'
import sys
from pathlib import Path
candidate = Path(sys.argv[1]).read_text()
original = Path(sys.argv[2]).read_text()
raise SystemExit(0 if candidate.rstrip("\n") == original.rstrip("\n") else 1)
PY
    then
        cp -- "$original" "$temporary"
    fi

    local minimal=0
    if [[ "$previous" == "absent" ]] && ! grep -Evq '^[[:space:]]*(#.*)?$' "$temporary"; then
        minimal=1
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        if [[ "$minimal" -eq 1 ]]; then
            log PLANO "Remover arquivo criado pelo módulo: $file"
        else
            log PLANO "Remover o bloco rice-terminal de: $file"
        fi
        rm -f -- "$temporary"
        REMOVED=$((REMOVED + 1))
        return 0
    fi

    if [[ "$minimal" -eq 1 ]]; then
        rm -- "$file"
        log OK "Removido arquivo criado pelo módulo: $file"
    else
        local mode
        mode="$(stat -c '%a' -- "$file")"
        chmod "$mode" -- "$temporary"
        if [[ -L "$file" ]]; then
            cat -- "$temporary" >"$(readlink -f -- "$file")"
            rm -f -- "$temporary"
        else
            mv -f -- "$temporary" "$file"
        fi
        log OK "Bloco rice-terminal removido de: $file"
    fi
    rm -f -- "$temporary"
    REMOVED=$((REMOVED + 1))
}

remove_file() {
    local destination="$1"
    local recorded="$2"
    local previous="$3"

    if [[ ! -e "$destination" && ! -L "$destination" ]]; then
        log OK "Já ausente: $destination"
        return 0
    fi
    local current_checksum
    current_checksum="$(path_checksum "$destination")"

    # No modo dry-run, o rollback da experiência não é aplicado. Se ele vai
    # restaurar o arquivo anterior, a comparação usa o conteúdo restaurado,
    # que é o estado encontrado pela remoção funcional na execução real.
    if [[ "$DRY_RUN" -eq 1 && -f "$EXPERIENCE_MANIFEST" ]]; then
        local restored_checksum
        restored_checksum="$(python3 - "$EXPERIENCE_MANIFEST" "$destination" "$HOME" <<'PY'
import hashlib, json, os, sys
from pathlib import Path

manifest, destination, home = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
data = json.loads(manifest.read_text())
item = data.get("files", {}).get(str(destination))
if not item:
    sys.exit(0)

def digest(path):
    if path.is_symlink():
        return "link:" + hashlib.sha256(os.readlink(path).encode()).hexdigest()
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    if path.is_dir():
        return "dir"
    return "missing"

if digest(destination) != item.get("digest"):
    sys.exit(0)
if item.get("previous") != "present":
    print("missing")
    sys.exit(0)
try:
    key = destination.relative_to(home)
except ValueError:
    key = Path(str(destination).lstrip("/"))
saved = manifest.parent / "original" / "files" / key
if saved.is_symlink():
    print("link:" + hashlib.sha256(os.readlink(saved).encode()).hexdigest())
elif saved.is_file():
    print(hashlib.sha256(saved.read_bytes()).hexdigest())
PY
)"
        if [[ -n "$restored_checksum" ]]; then
            current_checksum="$restored_checksum"
        fi
    fi

    if [[ "$current_checksum" != "$recorded" ]]; then
        log AVISO "Preservado porque foi modificado depois da instalação: $destination"
        PRESERVED=$((PRESERVED + 1))
        return 0
    fi

    local state="$previous"
    if original_state "$destination" >/dev/null 2>&1; then
        state="$(original_state "$destination")"
    fi

    if [[ "$state" == "present" ]]; then
        local saved="$ORIGINAL_ROOT/files/$(relative_key "$destination")"
        if [[ ! -e "$saved" && ! -L "$saved" ]]; then
            log AVISO "Cópia original ausente; arquivo preservado: $destination"
            PRESERVED=$((PRESERVED + 1))
            return 0
        fi
        if [[ "$DRY_RUN" -eq 1 ]]; then
            log PLANO "Restaurar o arquivo anterior ao módulo: $destination"
        else
            rm -- "$destination"
            cp -a -- "$saved" "$destination"
            log OK "Restaurado o arquivo anterior ao módulo: $destination"
        fi
        REMOVED=$((REMOVED + 1))
        return 0
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        log PLANO "Remover arquivo criado pelo módulo: $destination"
    else
        if [[ -d "$destination" && ! -L "$destination" ]]; then
            log AVISO "O caminho é um diretório e foi preservado: $destination"
            PRESERVED=$((PRESERVED + 1))
            return 0
        fi
        rm -- "$destination"
        log OK "Removido: $destination"
    fi
    REMOVED=$((REMOVED + 1))
}

remove_empty_dirs() {
    local dir
    for dir in \
        "$CONFIG_HOME/kitty/rice/modules" \
        "$CONFIG_HOME/kitty/rice/sessions" \
        "$CONFIG_HOME/kitty/rice/profiles" \
        "$CONFIG_HOME/kitty/rice" \
        "$CONFIG_HOME/rice-terminal/bash" \
        "$CONFIG_HOME/rice-terminal/zsh" \
        "$CONFIG_HOME/rice-terminal" \
        "$RUNTIME_COPY/bin" \
        "$RUNTIME_COPY/scripts/panel" \
        "$RUNTIME_COPY/scripts/automation" \
        "$RUNTIME_COPY/scripts/utilities" \
        "$RUNTIME_COPY/scripts" \
        "$RUNTIME_COPY/kitty/sessions" \
        "$RUNTIME_COPY/kitty/profiles" \
        "$RUNTIME_COPY/kitty" \
        "$RUNTIME_COPY/tests/fixtures" \
        "$RUNTIME_COPY/tests" \
        "$RUNTIME_COPY"; do
        [[ -d "$dir" && ! -L "$dir" ]] || continue
        if [[ -z "$(find "$dir" -mindepth 1 -print -quit)" ]]; then
            if [[ "$DRY_RUN" -eq 1 ]]; then
                log PLANO "Remover diretório vazio: $dir"
            else
                rmdir -- "$dir"
                log OK "Diretório vazio removido: $dir"
            fi
        fi
    done
}

clean_stale_sockets() {
    [[ -d "$RUNTIME_DIR" && ! -L "$RUNTIME_DIR" ]] || return 0
    [[ "$(stat -c '%u' -- "$RUNTIME_DIR")" == "$(id -u)" ]] || return 0
    local socket
    for socket in "$RUNTIME_DIR"/*.sock "$RUNTIME_DIR"/*.sock-[0-9]*; do
        [[ -S "$socket" && ! -L "$socket" ]] || continue
        [[ "$(stat -c '%u' -- "$socket")" == "$(id -u)" ]] || continue
        if kitten @ --to "unix:$socket" ls >/dev/null 2>&1; then
            log AVISO "Socket em uso, mantido: $socket. Encerre a instância antes de removê-lo."
            continue
        fi
        if [[ "$DRY_RUN" -eq 1 ]]; then
            log PLANO "Remover socket obsoleto: $socket"
        else
            rm -f -- "$socket"
            log OK "Socket obsoleto removido: $socket"
        fi
    done
    if [[ "$DRY_RUN" -eq 0 && -d "$RUNTIME_DIR" && -z "$(find "$RUNTIME_DIR" -mindepth 1 -print -quit)" ]]; then
        rmdir -- "$RUNTIME_DIR"
    fi
}

# A experiência Deep Atlantic tem manifesto próprio. O rollback restaura os
# arquivos anteriores e preserva arquivos modificados depois da instalação.
EXPERIENCE_MANIFEST="${XDG_STATE_HOME:-$HOME/.local/state}/rice/terminal/experience/manifest.json"
if [[ -f "$EXPERIENCE_MANIFEST" && -f "$MODULE_DIR/experience/deploy.py" ]]; then
    if [[ "$DRY_RUN" -eq 1 ]]; then
        log INFO "Plano de remoção da experiência Deep Atlantic:"
        python3 "$MODULE_DIR/experience/deploy.py" --rollback --dry-run || log AVISO "O plano da experiência Deep Atlantic retornou erro."
    else
        log INFO "Removendo a experiência Deep Atlantic e restaurando os arquivos anteriores."
        python3 "$MODULE_DIR/experience/deploy.py" --rollback || log AVISO "A remoção da experiência Deep Atlantic retornou erro."
    fi
fi

if [[ ! -f "$FILE_RECORD" ]]; then
    log INFO "Nenhum registro de arquivos instalados em $FILE_RECORD. Nenhum arquivo será removido."
    exit 0
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
    log INFO "Modo dry-run: nenhum arquivo será removido."
fi

snapshot="$(mktemp)"
cp -- "$FILE_RECORD" "$snapshot"

while IFS=$'\t' read -r destination kind checksum previous; do
    [[ -n "${destination:-}" ]] || continue
    if [[ "$kind" == "block" ]]; then
        remove_block "${destination#block:}" "$checksum" "$previous"
    else
        remove_file "$destination" "$checksum" "$previous"
    fi
done <"$snapshot"
rm -f -- "$snapshot"

remove_empty_dirs
clean_stale_sockets

if [[ "$DRY_RUN" -eq 0 && "$PRESERVED" -eq 0 && -f "$FILE_RECORD" ]]; then
    mv -f -- "$FILE_RECORD" "$STATE_HOME/installed-files.uninstalled-$(date '+%Y%m%d-%H%M%S').tsv"
fi

log INFO "Desinstalação concluída. Itens removidos ou restaurados: $REMOVED. Itens preservados: $PRESERVED."
log INFO "Os backups permanecem em $STATE_HOME/backups."
if [[ "$PRESERVED" -gt 0 ]]; then
    log INFO "Os itens preservados continuam registrados em $FILE_RECORD."
fi
log INFO "Módulo: $MODULE_DIR"
