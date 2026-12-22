#!/usr/bin/env bash
# RICE — módulo 01: Kitty + ambiente de terminal
# Instalador idempotente para Debian. Não altera Hyprland, o shell padrão
# nem serviços do sistema.

set -Eeuo pipefail

MODULE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}/rice-terminal"
BACKUP_ROOT="$STATE_HOME/backups"
ORIGINAL_ROOT="$STATE_HOME/original"
LOG_FILE="$STATE_HOME/install.log"
PACKAGE_RECORD="$STATE_HOME/installed-packages.txt"
FILE_RECORD="$STATE_HOME/installed-files.tsv"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
RUNTIME_COPY="$DATA_HOME/rice-terminal"
BIN_HOME="$HOME/.local/bin"
KITTY_BLOCK_BEGIN="# >>> rice-terminal >>>"
KITTY_BLOCK_END="# <<< rice-terminal <<<"
KITTY_INCLUDE_LINE="include rice/kitty.conf"

DRY_RUN=0
SKIP_OPTIONAL=0
WITH_OPTIONAL=0
NO_PACKAGES=0
ACTION="install"
RESTORE_TARGET=""
SHELL_CHOICE="auto"
ONLY_SELECTION=()

DO_KITTY=0
DO_CLI=0
DO_VISUAL=0
DO_SHELL=0
DO_KITTENS=0
DO_PANELS=0
DO_AUTOMATION=0
DO_SESSIONS=0

ONLY_VALUES="kitty, cli, visual, shell, kittens, panels, automation ou sessions"

BACKUP_DIR=""
CHANGES=0
FAILURES=0

BLOCK_BEGIN="# >>> rice-terminal >>>"
BLOCK_END="# <<< rice-terminal <<<"

# grupo|pacote|comando|descrição
# A lista é carregada dos manifestos em manifests/.
PACKAGES=()

load_manifests() {
    local manifest line
    PACKAGES=()
    for manifest in "$MODULE_DIR/manifests/core.txt" "$MODULE_DIR/manifests/visual-cli.txt" "$MODULE_DIR/manifests/optional.txt"; do
        [[ -f "$manifest" ]] || die "Manifesto ausente: $manifest"
        while IFS= read -r line || [[ -n "$line" ]]; do
            [[ -z "$line" || "$line" == \#* ]] && continue
            PACKAGES+=("$line")
        done <"$manifest"
    done
}

usage() {
    cat <<'EOF'
RICE — módulo de terminal baseado no Kitty

Uso:
  ./install.sh
  ./install.sh --help
  ./install.sh --dry-run
  ./install.sh --list
  ./install.sh --only kitty
  ./install.sh --only cli
  ./install.sh --only visual
  ./install.sh --only shell
  ./install.sh --only kittens
  ./install.sh --only panels
  ./install.sh --only automation
  ./install.sh --only sessions
  ./install.sh --skip-optional

Opções adicionais:
  --with-optional          Inclui o grupo opcional de ferramentas.
  --shell auto|fish|bash|zsh|all
                           Shell cuja integração complementar será instalada.
                           auto usa o shell de login. O shell padrão não é alterado.
  --no-packages            Configura arquivos sem instalar pacotes.
  --validate               Valida as configurações do repositório e encerra.
  --list-backups           Lista os backups criados por este módulo.
  --restore [latest|original|DIRETÓRIO]
                           Restaura o backup mais recente, o estado anterior ao
                           módulo ou um backup indicado.
  --uninstall-optional     Remove apenas pacotes opcionais instalados por este módulo.

Desinstalação dos arquivos criados pelo módulo:
  ./uninstall.sh
  ./uninstall.sh --dry-run

A configuração funcional é instalada em ~/.config/kitty/rice/.
O ~/.config/kitty/kitty.conf existente é preservado e recebe apenas um bloco
marcado que inclui a configuração gerenciada. Os arquivos visuais do módulo,
a paleta e a configuração do CAVA não são copiados para a configuração ativa.

O modo padrão instala Kitty, as ferramentas, a configuração funcional, os
kittens, os painéis, a automação, as sessões e a integração do shell de login.
O grupo opcional fica de fora, salvo com --with-optional.
EOF
}

timestamp() {
    date '+%Y-%m-%d %H:%M:%S'
}

log_line() {
    local level="$1"
    shift
    printf '[%s] [%s] %s\n' "$(timestamp)" "$level" "$*"
    if [[ "$DRY_RUN" -eq 0 && "$ACTION" != "list" && "$ACTION" != "validate" && "$ACTION" != "list-backups" ]]; then
        if [[ -d "$STATE_HOME" || "$ACTION" == "install" || "$ACTION" == "restore" || "$ACTION" == "uninstall-optional" ]]; then
            mkdir -p -- "$STATE_HOME"
            printf '[%s] [%s] %s\n' "$(timestamp)" "$level" "$*" >>"$LOG_FILE"
        fi
    fi
}

info() { log_line "INFO" "$@"; }
ok() { log_line "OK" "$@"; }
warn() { log_line "AVISO" "$@"; }
fail() { log_line "ERRO" "$@"; FAILURES=$((FAILURES + 1)); }
plan() { log_line "PLANO" "$@"; }

die() {
    printf '[%s] [ERRO] %s\n' "$(timestamp)" "$*" >&2
    exit 1
}

on_error() {
    local status=$?
    printf '[%s] [ERRO] O instalador parou na linha %s com status %s.\n' "$(timestamp)" "${BASH_LINENO[0]:-?}" "$status" >&2
    exit "$status"
}
trap on_error ERR

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            -h|--help)
                usage
                exit 0
                ;;
            --dry-run)
                DRY_RUN=1
                ;;
            --only)
                [[ $# -ge 2 ]] || die "--only exige um valor: $ONLY_VALUES."
                case "$2" in
                    kitty|cli|visual|shell|kittens|panels|automation|sessions) ONLY_SELECTION+=("$2") ;;
                    *) die "Valor inválido para --only: $2. Use $ONLY_VALUES." ;;
                esac
                shift
                ;;
            --only=*)
                local value="${1#--only=}"
                case "$value" in
                    kitty|cli|visual|shell|kittens|panels|automation|sessions) ONLY_SELECTION+=("$value") ;;
                    *) die "Valor inválido para --only: $value. Use $ONLY_VALUES." ;;
                esac
                ;;
            --skip-optional)
                SKIP_OPTIONAL=1
                ;;
            --with-optional)
                WITH_OPTIONAL=1
                ;;
            --list)
                ACTION="list"
                ;;
            --list-backups)
                ACTION="list-backups"
                ;;
            --validate)
                ACTION="validate"
                ;;
            --no-packages)
                NO_PACKAGES=1
                ;;
            --shell)
                [[ $# -ge 2 ]] || die "--shell exige auto, fish, bash, zsh ou all."
                SHELL_CHOICE="$2"
                shift
                ;;
            --shell=*)
                SHELL_CHOICE="${1#--shell=}"
                ;;
            --restore)
                ACTION="restore"
                if [[ $# -ge 2 && "$2" != --* ]]; then
                    RESTORE_TARGET="$2"
                    shift
                else
                    RESTORE_TARGET="latest"
                fi
                ;;
            --restore=*)
                ACTION="restore"
                RESTORE_TARGET="${1#--restore=}"
                ;;
            --uninstall-optional)
                ACTION="uninstall-optional"
                ;;
            *)
                die "Argumento desconhecido: $1. Use --help para ver as opções."
                ;;
        esac
        shift
    done

    case "$SHELL_CHOICE" in
        auto|fish|bash|zsh|all) ;;
        *) die "Valor inválido para --shell: $SHELL_CHOICE." ;;
    esac

    if [[ "$WITH_OPTIONAL" -eq 1 && "$SKIP_OPTIONAL" -eq 1 ]]; then
        die "--with-optional e --skip-optional não podem ser usados juntos."
    fi

    if [[ ${#ONLY_SELECTION[@]} -eq 0 ]]; then
        DO_KITTY=1
        DO_CLI=1
        DO_VISUAL=1
        DO_SHELL=1
        DO_KITTENS=1
        DO_PANELS=1
        DO_AUTOMATION=1
        DO_SESSIONS=1
    else
        local item
        for item in "${ONLY_SELECTION[@]}"; do
            case "$item" in
                kitty) DO_KITTY=1 ;;
                cli) DO_CLI=1 ;;
                visual) DO_VISUAL=1 ;;
                shell) DO_SHELL=1 ;;
                kittens) DO_KITTENS=1 ;;
                panels) DO_PANELS=1 ;;
                automation) DO_AUTOMATION=1 ;;
                sessions) DO_SESSIONS=1 ;;
            esac
        done
    fi
}

check_environment() {
    if [[ "${EUID}" -eq 0 ]]; then
        die "Execute o instalador como usuário comum. O sudo é usado apenas para instalar pacotes."
    fi
    [[ -n "${HOME:-}" && -d "$HOME" ]] || die "HOME não está definido ou não existe."

    if [[ ! -r /etc/os-release ]]; then
        die "Não foi possível ler /etc/os-release para identificar a distribuição."
    fi
    # shellcheck source=/dev/null
    . /etc/os-release
    if [[ "${ID:-}" != "debian" ]]; then
        die "Este módulo foi preparado para Debian. Distribuição detectada: ${PRETTY_NAME:-${ID:-desconhecida}}."
    fi
    info "Distribuição: ${PRETTY_NAME:-Debian} (${VERSION_ID:-versão desconhecida})"

    command -v dpkg-query >/dev/null 2>&1 || die "dpkg-query não encontrado."
    command -v apt-get >/dev/null 2>&1 || die "apt-get não encontrado."
    command -v apt-cache >/dev/null 2>&1 || die "apt-cache não encontrado."
}

package_installed() {
    local status
    status="$(dpkg-query -W -f='${db:Status-Abbrev}' "$1" 2>/dev/null || true)"
    [[ "$status" == "ii "* ]]
}

package_version() {
    dpkg-query -W -f='${Version}' "$1" 2>/dev/null || true
}

package_candidate() {
    apt-cache policy "$1" 2>/dev/null | awk '/Candidato:|Candidate:/ { print $2; exit }'
}

package_available() {
    local candidate
    candidate="$(package_candidate "$1")"
    [[ -n "$candidate" && "$candidate" != "(none)" && "$candidate" != "(nenhum)" ]]
}

command_exists() {
    local command_name="$1"
    [[ "$command_name" == "__none__" ]] && return 1
    command -v "$command_name" >/dev/null 2>&1 && return 0
    [[ -x "/usr/games/$command_name" ]] && return 0
    return 1
}

login_shell() {
    local shell_path
    shell_path="$(getent passwd "$(id -un)" | awk -F: '{ print $7 }')"
    if [[ -z "$shell_path" ]]; then
        shell_path="${SHELL:-}"
    fi
    basename -- "${shell_path:-unknown}"
}

selected_shells() {
    case "$SHELL_CHOICE" in
        all)
            local shell_name
            for shell_name in fish bash zsh; do
                command -v "$shell_name" >/dev/null 2>&1 && printf '%s\n' "$shell_name"
            done
            ;;
        auto)
            login_shell
            ;;
        *)
            printf '%s\n' "$SHELL_CHOICE"
            ;;
    esac
}

group_selected() {
    case "$1" in
        kitty) [[ "$DO_KITTY" -eq 1 || "$DO_KITTENS" -eq 1 || "$DO_PANELS" -eq 1 || "$DO_AUTOMATION" -eq 1 || "$DO_SESSIONS" -eq 1 ]] ;;
        cli) [[ "$DO_CLI" -eq 1 ]] ;;
        visual) [[ "$DO_VISUAL" -eq 1 ]] ;;
        shell) [[ "$DO_SHELL" -eq 1 ]] ;;
        optional)
            [[ "$WITH_OPTIONAL" -eq 1 && "$SKIP_OPTIONAL" -eq 0 && ${#ONLY_SELECTION[@]} -eq 0 ]]
            ;;
        *) return 1 ;;
    esac
}

list_modules() {
    printf 'Módulos do instalador:\n'
    printf '  %-10s %s\n' "kitty" "Kitty, integração com o shell do Kitty e configuração modular"
    printf '  %-10s %s\n' "visual" "CAVA, CBonsai e CMatrix"
    printf '  %-10s %s\n' "cli" "Ferramentas de produtividade"
    printf '  %-10s %s\n' "shell" "Integração complementar, autocomplete, FZF e Zoxide"
    printf '  %-10s %s\n' "kittens" "Integração dos kittens nativos: hints, diff, icat, SSH e Unicode"
    printf '  %-10s %s\n' "panels" "Scripts dos painéis do Kitty"
    printf '  %-10s %s\n' "automation" "Controle remoto por socket Unix, acesso rápido e wrappers"
    printf '  %-10s %s\n' "sessions" "Sessões general, development, homelab e ai-lab"
    printf '  %-10s %s\n' "optional" "Ferramentas adicionais, instaladas somente com --with-optional"
    printf '\nShell de login: %s\n' "$(login_shell)"
    printf '\nFerramentas:\n'
    printf '  %-9s %-26s %-10s %-14s %s\n' "GRUPO" "PACOTE" "COMANDO" "ESTADO" "DESCRIÇÃO"

    local entry group package command description state candidate
    for entry in "${PACKAGES[@]}"; do
        IFS='|' read -r group package command description <<<"$entry"
        if package_installed "$package"; then
            state="instalado"
        elif command_exists "$command"; then
            state="comando local"
        elif package_available "$package"; then
            state="disponível"
        else
            state="indisponível"
        fi
        candidate="$(package_version "$package")"
        [[ -n "$candidate" ]] || candidate="-"
        printf '  %-9s %-26s %-10s %-14s %s\n' "$group" "$package" "$command" "$state" "$description"
    done

    printf '\nObservações:\n'
    printf '  - cbonsai é o pacote nativo do Debian e instala /usr/games/cbonsai.\n'
    printf '  - tealdeer fornece o comando tldr.\n'
    printf '  - fd-find fornece fdfind. O comando fd local, se existir, é preservado.\n'
    printf '  - bat fornece batcat. O comando bat local, se existir, é preservado.\n'
    printf '  - yq instalado pelo pacote yq é a implementação kislyuk. yq-go é outro programa e não é instalado.\n'
    printf '  - yazi não possui pacote nos repositórios habilitados; um binário local existente é preservado.\n'
}

ensure_backup_dir() {
    if [[ -n "$BACKUP_DIR" ]]; then
        return 0
    fi
    local stamp
    stamp="$(date '+%Y%m%d-%H%M%S')-$$"
    BACKUP_DIR="$BACKUP_ROOT/$stamp"
    if [[ "$DRY_RUN" -eq 1 ]]; then
        plan "Backup seria criado em: $BACKUP_DIR"
        return 0
    fi
    mkdir -p -- "$BACKUP_DIR/files"
    chmod 700 -- "$STATE_HOME" "$BACKUP_ROOT" "$BACKUP_DIR"
    {
        printf 'Backup do módulo de terminal do RICE\n'
        printf 'Criado em: %s\n' "$(timestamp)"
        printf 'Diretório do módulo: %s\n' "$MODULE_DIR"
    } >"$BACKUP_DIR/MANIFEST.txt"
    : >"$BACKUP_DIR/manifest.tsv"
    info "Backup desta execução: $BACKUP_DIR"
}

relative_key() {
    local path="$1"
    if [[ "$path" == "$HOME/"* ]]; then
        printf '%s' "${path#"$HOME"/}"
    else
        printf '%s' "${path#/}"
    fi
}

record_manifest() {
    local action="$1"
    local destination="$2"
    local backup_rel="$3"
    local existed="$4"
    printf '%s\t%s\t%s\t%s\n' "$action" "$destination" "$backup_rel" "$existed" >>"$BACKUP_DIR/manifest.tsv"
}

save_original() {
    local destination="$1"
    local key original
    key="$(relative_key "$destination")"
    original="$ORIGINAL_ROOT/files/$key"
    local marker="$ORIGINAL_ROOT/entries.tsv"

    mkdir -p -- "$ORIGINAL_ROOT/files"
    chmod 700 -- "$ORIGINAL_ROOT"
    touch -- "$marker"

    if awk -F '\t' -v dest="$destination" '$1 == dest { found = 1 } END { exit !found }' "$marker"; then
        return 0
    fi

    if [[ -e "$destination" || -L "$destination" ]]; then
        mkdir -p -- "$(dirname -- "$original")"
        cp -a -- "$destination" "$original"
        printf '%s\t%s\tpresent\n' "$destination" "$key" >>"$marker"
    else
        printf '%s\t%s\tabsent\n' "$destination" "$key" >>"$marker"
    fi
}

backup_existing() {
    local destination="$1"
    local key backup_path
    ensure_backup_dir
    key="$(relative_key "$destination")"
    backup_path="$BACKUP_DIR/files/$key"

    if [[ "$DRY_RUN" -eq 1 ]]; then
        if [[ -e "$destination" || -L "$destination" ]]; then
            plan "Backup de $destination em $backup_path"
        else
            plan "Registrar que $destination não existia antes"
        fi
        return 0
    fi

    save_original "$destination"
    if [[ -e "$destination" || -L "$destination" ]]; then
        mkdir -p -- "$(dirname -- "$backup_path")"
        cp -a -- "$destination" "$backup_path"
        record_manifest "replace" "$destination" "$key" "present"
        info "Backup salvo: $destination -> $backup_path"
    else
        record_manifest "create" "$destination" "$key" "absent"
    fi
}

same_content() {
    local source="$1"
    local destination="$2"
    # Um link simbólico para um arquivo com o mesmo conteúdo é equivalente.
    # O deployment da experiência Deep Atlantic usa links para o repositório.
    [[ -f "$destination" ]] || return 1
    cmp -s -- "$source" "$destination"
}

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

recorded_checksum() {
    local destination="$1"
    [[ -f "$FILE_RECORD" ]] || return 1
    awk -F '\t' -v dest="$destination" '$1 == dest { value = $3; found = 1 } END { if (found) print value; else exit 1 }' "$FILE_RECORD"
}

recorded_previous() {
    local destination="$1"
    [[ -f "$FILE_RECORD" ]] || return 1
    awk -F '\t' -v dest="$destination" '$1 == dest { value = $4; found = 1 } END { if (found) print value; else exit 1 }' "$FILE_RECORD"
}

record_installed_file() {
    local destination="$1"
    local kind="$2"
    local previous="$3"
    local checksum temporary
    [[ "$DRY_RUN" -eq 0 ]] || return 0
    mkdir -p -- "$STATE_HOME"
    checksum="$(path_checksum "$destination")"
    temporary="$(mktemp)"
    if [[ -f "$FILE_RECORD" ]]; then
        awk -F '\t' -v dest="$destination" '$1 != dest' "$FILE_RECORD" >"$temporary"
        if recorded_previous "$destination" >/dev/null 2>&1; then
            previous="$(recorded_previous "$destination")"
        fi
    fi
    printf '%s\t%s\t%s\t%s\n' "$destination" "$kind" "$checksum" "$previous" >>"$temporary"
    mv -f -- "$temporary" "$FILE_RECORD"
    chmod 600 -- "$FILE_RECORD"
}

modified_after_install() {
    local destination="$1"
    local recorded
    recorded="$(recorded_checksum "$destination" 2>/dev/null)" || return 1
    [[ -e "$destination" || -L "$destination" ]] || return 1
    [[ "$(path_checksum "$destination")" != "$recorded" ]]
}

install_file() {
    local source="$1"
    local destination="$2"
    local mode="${3:-0644}"

    [[ -f "$source" ]] || die "Arquivo de origem ausente: $source"

    local previous="absent"
    if [[ -e "$destination" || -L "$destination" ]]; then
        previous="present"
    fi

    if same_content "$source" "$destination"; then
        local current_mode
        current_mode="$(stat -c '%a' -- "$destination")"
        # O link do deployment da experiência aponta para a origem no repositório.
        # Nesse caso o conteúdo é o da origem, e o modo do arquivo de origem
        # não precisa coincidir com o modo pedido para uma cópia.
        if [[ -L "$destination" && "$(readlink -f -- "$destination")" == "$(readlink -f -- "$source")" ]]; then
            ok "Sem alteração: $destination"
            return 0
        fi
        if [[ "$current_mode" == "${mode#0}" || "$current_mode" == "$mode" ]]; then
            ok "Sem alteração: $destination"
            if ! recorded_checksum "$destination" >/dev/null 2>&1; then
                # Arquivo idêntico que já existia antes do módulo não é adotado
                # como arquivo criado pelo módulo.
                :
            else
                record_installed_file "$destination" file "$previous"
            fi
            return 0
        fi
    fi

    if modified_after_install "$destination"; then
        warn "Preservado porque foi modificado depois da instalação pelo módulo: $destination"
        return 0
    fi

    if [[ -e "$destination" || -L "$destination" ]]; then
        if [[ "$DRY_RUN" -eq 1 ]]; then
            plan "Atualizar $destination a partir de $source"
        fi
        backup_existing "$destination"
    else
        if [[ "$DRY_RUN" -eq 1 ]]; then
            plan "Criar $destination a partir de $source"
        fi
        backup_existing "$destination"
    fi

    CHANGES=$((CHANGES + 1))
    if [[ "$DRY_RUN" -eq 1 ]]; then
        return 0
    fi

    mkdir -p -- "$(dirname -- "$destination")"
    if [[ -L "$destination" ]]; then
        rm -- "$destination"
    elif [[ -d "$destination" ]]; then
        die "O destino é um diretório e não será substituído: $destination"
    fi
    local temporary
    temporary="$(mktemp -- "$(dirname -- "$destination")/.rice-terminal.XXXXXX")"
    cp -- "$source" "$temporary"
    chmod "$mode" -- "$temporary"
    mv -f -- "$temporary" "$destination"
    record_installed_file "$destination" file "$previous"
    ok "Instalado: $destination"
}

write_block_file() {
    local rc_file="$1"
    local source_line="$2"
    local output="$3"
    local inside=0
    local found=0

    : >"$output"
    if [[ -f "$rc_file" ]]; then
        while IFS= read -r line || [[ -n "$line" ]]; do
            if [[ "$line" == "$BLOCK_BEGIN" ]]; then
                inside=1
                found=1
                printf '%s\n' "$BLOCK_BEGIN" >>"$output"
                printf '%s\n' "$source_line" >>"$output"
                printf '%s\n' "$BLOCK_END" >>"$output"
                continue
            fi
            if [[ "$inside" -eq 1 ]]; then
                if [[ "$line" == "$BLOCK_END" ]]; then
                    inside=0
                fi
                continue
            fi
            printf '%s\n' "$line" >>"$output"
        done <"$rc_file"
    fi

    if [[ "$found" -eq 0 ]]; then
        if [[ -s "$output" ]]; then
            printf '\n' >>"$output"
        fi
        printf '%s\n' "$BLOCK_BEGIN" >>"$output"
        printf '%s\n' "$source_line" >>"$output"
        printf '%s\n' "$BLOCK_END" >>"$output"
    fi
}

install_rc_block() {
    local rc_file="$1"
    local source_line="$2"
    local temporary
    temporary="$(mktemp)"
    write_block_file "$rc_file" "$source_line" "$temporary"

    if [[ -f "$rc_file" ]] && cmp -s -- "$temporary" "$rc_file"; then
        ok "Bloco rice-terminal já presente e atualizado: $rc_file"
        rm -f -- "$temporary"
        return 0
    fi

    if modified_block "$rc_file" "$BLOCK_BEGIN" "$BLOCK_END"; then
        warn "O bloco rice-terminal em $rc_file foi modificado depois da instalação e foi preservado."
        rm -f -- "$temporary"
        return 0
    fi
    local previous="absent"
    [[ -e "$rc_file" ]] && previous="present"
    install_file "$temporary" "$rc_file" "0644"
    rm -f -- "$temporary"
    if [[ "$DRY_RUN" -eq 0 ]]; then
        record_block "$rc_file" "$BLOCK_BEGIN" "$BLOCK_END" "$previous"
        # O arquivo do shell pertence ao usuário. O registro de arquivo inteiro
        # não deve fazer a desinstalação substituí-lo por completo.
        forget_installed_file "$rc_file"
    fi
}

block_text() {
    local file="$1" begin="$2" end="$3"
    [[ -f "$file" ]] || return 0
    awk -v begin="$begin" -v end="$end" '
        $0 == begin { inside = 1 }
        inside { print }
        inside && $0 == end { inside = 0 }
    ' "$file"
}

block_checksum() {
    block_text "$1" "$2" "$3" | sha256sum | awk '{print $1}'
}

record_block() {
    local file="$1" begin="$2" end="$3" previous="$4"
    local key="block:$file"
    local checksum temporary
    checksum="$(block_checksum "$file" "$begin" "$end")"
    mkdir -p -- "$STATE_HOME"
    temporary="$(mktemp)"
    if [[ -f "$FILE_RECORD" ]]; then
        awk -F '\t' -v dest="$key" '$1 != dest' "$FILE_RECORD" >"$temporary"
        if recorded_previous "$key" >/dev/null 2>&1; then
            previous="$(recorded_previous "$key")"
        fi
    fi
    printf '%s\t%s\t%s\t%s\n' "$key" "block" "$checksum" "$previous" >>"$temporary"
    mv -f -- "$temporary" "$FILE_RECORD"
    chmod 600 -- "$FILE_RECORD"
}

modified_block() {
    local file="$1" begin="$2" end="$3"
    local recorded
    recorded="$(recorded_checksum "block:$file" 2>/dev/null)" || return 1
    grep -Fxq -- "$begin" "$file" 2>/dev/null || return 1
    [[ "$(block_checksum "$file" "$begin" "$end")" != "$recorded" ]]
}

forget_installed_file() {
    local destination="$1"
    [[ -f "$FILE_RECORD" ]] || return 0
    local temporary
    temporary="$(mktemp)"
    awk -F '\t' -v dest="$destination" '$1 != dest' "$FILE_RECORD" >"$temporary"
    mv -f -- "$temporary" "$FILE_RECORD"
}

record_installed_package() {
    local package="$1"
    local group="$2"
    mkdir -p -- "$STATE_HOME"
    touch -- "$PACKAGE_RECORD"
    if ! awk -F '\t' -v pkg="$package" '$1 == pkg { found = 1 } END { exit !found }' "$PACKAGE_RECORD"; then
        printf '%s\t%s\t%s\n' "$package" "$group" "$(timestamp)" >>"$PACKAGE_RECORD"
    fi
}

install_packages() {
    if [[ "$NO_PACKAGES" -eq 1 ]]; then
        info "Instalação de pacotes ignorada por --no-packages."
        return 0
    fi

    local -a missing=()
    local -a missing_groups=()
    local entry group package command description

    info "Verificando pacotes."
    for entry in "${PACKAGES[@]}"; do
        IFS='|' read -r group package command description <<<"$entry"
        group_selected "$group" || continue

        if [[ "$group" == "shell" && "$package" == "bash-completion" ]]; then
            local shells
            shells="$(selected_shells)"
            if [[ "$SHELL_CHOICE" != "all" && "$shells" != *bash* ]]; then
                info "bash-completion: não necessário para o shell selecionado (${shells:-nenhum})."
                continue
            fi
        fi

        if package_installed "$package"; then
            ok "$package já instalado ($(package_version "$package"))."
            if [[ "$package" == "kitty" ]]; then
                local candidate
                candidate="$(package_candidate kitty)"
                if [[ -n "$candidate" && "$candidate" != "$(package_version kitty)" ]]; then
                    info "Há uma versão candidata do Kitty: $candidate. O instalador não atualiza pacotes já instalados."
                fi
                if command -v kitty >/dev/null 2>&1; then
                    info "Versão do Kitty em uso: $(kitty --version 2>/dev/null | head -n 1)"
                fi
            fi
            continue
        fi

        if command_exists "$command"; then
            ok "$package não está instalado pelo APT, mas o comando $command já está disponível em $(command -v "$command" 2>/dev/null || printf '/usr/games/%s' "$command"). O binário existente será preservado."
            continue
        fi

        if ! package_available "$package"; then
            if [[ "$group" == "kitty" ]]; then
                fail "Pacote essencial indisponível nos repositórios habilitados: $package"
            else
                warn "Pacote indisponível nos repositórios habilitados, ignorado: $package ($description)"
            fi
            continue
        fi

        if [[ "$DRY_RUN" -eq 1 ]]; then
            plan "Instalar pacote $package ($(package_candidate "$package")) via APT — $description"
        else
            info "Será instalado: $package ($(package_candidate "$package")) — $description"
        fi
        missing+=("$package")
        missing_groups+=("$group")
    done

    if [[ ${#missing[@]} -eq 0 ]]; then
        ok "Nenhum pacote novo precisa ser instalado."
        return 0
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        plan "Comando de instalação: sudo apt-get install -y --no-install-recommends ${missing[*]}"
        return 0
    fi

    command -v sudo >/dev/null 2>&1 || die "sudo não encontrado. Instale os pacotes manualmente: ${missing[*]}"
    info "Executando: sudo apt-get install -y --no-install-recommends ${missing[*]}"
    if ! sudo apt-get install -y --no-install-recommends "${missing[@]}"; then
        fail "A instalação de pacotes pelo APT falhou."
        return 1
    fi

    local index
    for index in "${!missing[@]}"; do
        package="${missing[$index]}"
        if package_installed "$package"; then
            record_installed_package "$package" "${missing_groups[$index]}"
            ok "Pacote instalado: $package ($(package_version "$package"))"
        else
            fail "O pacote $package não aparece como instalado após o APT."
        fi
    done
}

functional_config_selected() {
    [[ "$DO_KITTY" -eq 1 || "$DO_KITTENS" -eq 1 || "$DO_PANELS" -eq 1 || "$DO_AUTOMATION" -eq 1 || "$DO_SESSIONS" -eq 1 ]]
}

install_kitty_block() {
    local conf="$CONFIG_HOME/kitty/kitty.conf"
    local temporary previous="absent"
    temporary="$(mktemp)"

    if [[ -e "$conf" ]]; then
        previous="present"
    fi

    if modified_block "$conf" "$KITTY_BLOCK_BEGIN" "$KITTY_BLOCK_END"; then
        warn "O bloco rice-terminal em $conf foi modificado depois da instalação e foi preservado."
        rm -f -- "$temporary"
        return 0
    fi

    local inside=0 found=0
    : >"$temporary"
    if [[ -f "$conf" ]]; then
        while IFS= read -r line || [[ -n "$line" ]]; do
            if [[ "$line" == "$KITTY_BLOCK_BEGIN" ]]; then
                inside=1
                found=1
                printf '%s\n%s\n%s\n%s\n' "$KITTY_BLOCK_BEGIN" "# Configuração funcional gerenciada pelo módulo de terminal do RICE." "$KITTY_INCLUDE_LINE" "$KITTY_BLOCK_END" >>"$temporary"
                continue
            fi
            if [[ "$inside" -eq 1 ]]; then
                [[ "$line" == "$KITTY_BLOCK_END" ]] && inside=0
                continue
            fi
            printf '%s\n' "$line" >>"$temporary"
        done <"$conf"
    else
        printf '%s\n' "# Configuração mínima criada pelo módulo de terminal do RICE." >>"$temporary"
        printf '%s\n' "# Nenhum valor visual é definido aqui. O Kitty usa os padrões para opções ausentes." >>"$temporary"
    fi

    if [[ "$found" -eq 0 ]]; then
        if [[ -s "$temporary" ]]; then
            printf '\n' >>"$temporary"
        fi
        printf '%s\n' "$KITTY_BLOCK_BEGIN" >>"$temporary"
        printf '%s\n' "# Configuração funcional gerenciada pelo módulo de terminal do RICE." >>"$temporary"
        printf '%s\n' "$KITTY_INCLUDE_LINE" >>"$temporary"
        printf '%s\n' "$KITTY_BLOCK_END" >>"$temporary"
    fi

    if [[ -f "$conf" ]] && cmp -s -- "$temporary" "$conf"; then
        ok "Bloco rice-terminal já presente em: $conf"
        rm -f -- "$temporary"
        [[ "$DRY_RUN" -eq 1 ]] || record_block "$conf" "$KITTY_BLOCK_BEGIN" "$KITTY_BLOCK_END" "$previous"
        return 0
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        if [[ "$previous" == "present" ]]; then
            plan "Adicionar o bloco rice-terminal ao final de $conf, preservando o conteúdo existente"
        else
            plan "Criar configuração mínima $conf com o bloco rice-terminal"
        fi
    fi
    backup_existing "$conf"
    CHANGES=$((CHANGES + 1))
    if [[ "$DRY_RUN" -eq 1 ]]; then
        rm -f -- "$temporary"
        return 0
    fi
    mkdir -p -- "$(dirname -- "$conf")"
    if [[ -L "$conf" ]]; then
        warn "O arquivo $conf é um link simbólico. O bloco será gravado no arquivo apontado, preservando o link."
        local target
        target="$(readlink -f -- "$conf")"
        cat -- "$temporary" >"$target"
    else
        local mode="0644"
        [[ -f "$conf" ]] && mode="$(stat -c '%a' -- "$conf")"
        local staged
        staged="$(mktemp -- "$(dirname -- "$conf")/.rice-terminal.XXXXXX")"
        cp -- "$temporary" "$staged"
        chmod "$mode" -- "$staged"
        mv -f -- "$staged" "$conf"
    fi
    rm -f -- "$temporary"
    record_block "$conf" "$KITTY_BLOCK_BEGIN" "$KITTY_BLOCK_END" "$previous"
    ok "Bloco rice-terminal gravado em: $conf"
}

install_kitty_config() {
    functional_config_selected || return 0
    local managed="$CONFIG_HOME/kitty/rice"
    info "Instalando a configuração funcional em $managed."
    info "Os arquivos visuais de $MODULE_DIR/kitty e a paleta não são instalados."

    install_file "$MODULE_DIR/kitty/rice/kitty.conf" "$managed/kitty.conf"
    local module
    for module in functionality shell-integration keybinds sessions; do
        install_file "$MODULE_DIR/kitty/rice/modules/$module.conf" "$managed/modules/$module.conf"
    done

    if [[ "$DO_KITTY" -eq 1 || "$DO_SESSIONS" -eq 1 ]]; then
        local session
        for session in general development homelab ai-lab media; do
            install_file "$MODULE_DIR/kitty/sessions/$session.conf" "$managed/sessions/$session.conf"
        done
    fi
    if [[ "$DO_KITTY" -eq 1 || "$DO_AUTOMATION" -eq 1 || "$DO_PANELS" -eq 1 ]]; then
        install_file "$MODULE_DIR/kitty/profiles/remote-control.conf" "$managed/profiles/remote-control.conf"
    fi
    if [[ "$DO_KITTY" -eq 1 || "$DO_AUTOMATION" -eq 1 || "$DO_KITTENS" -eq 1 ]]; then
        install_file "$MODULE_DIR/kitty/quick-access-terminal.conf" "$CONFIG_HOME/kitty/rice/quick-access-terminal.conf"
    fi

    install_kitty_block
    report_feature_compatibility
}

report_feature_compatibility() {
    command -v kitty >/dev/null 2>&1 || {
        warn "Kitty não encontrado. A compatibilidade dos recursos não foi verificada."
        return 0
    }
    local version
    version="$(kitty --version 2>/dev/null | awk '{print $2; exit}')"
    info "Versão do Kitty detectada: ${version:-desconhecida}"
    if kitty +kitten panel --help >/dev/null 2>&1; then
        ok "Painel disponível por: kitty +kitten panel"
    else
        warn "Painel indisponível nesta versão do Kitty."
    fi

    local feature minimum alternative
    while IFS='|' read -r feature minimum alternative; do
        if [[ "$(printf '%s\n%s\n' "$minimum" "$version" | sort -V | head -n 1)" == "$minimum" ]]; then
            ok "$feature disponível no Kitty $version."
        else
            warn "$feature requer Kitty $minimum. Versão instalada: $version. Alternativa: $alternative. O Kitty não será atualizado automaticamente."
        fi
    done <<'EOF'
kitten quick-access-terminal|0.42.0|rice-terminal quick-access, com instância única e área de trabalho especial do Hyprland
ação save_as_session|0.43.0|rice-terminal session save, a partir de kitten @ ls
kitten choose-files|0.45.0|rice-terminal choose, com fzf
paleta nativa de comandos|0.46.0|rice-terminal shortcuts, no atalho ctrl+shift+f3
kitten dnd|0.47.0|arrastar e soltar arquivos na janela do Kitty
EOF
    info "Os pacotes oficiais do Debian são a origem preferida. Nenhuma atualização do Kitty e nenhum repositório externo são adicionados."
}

install_runtime() {
    functional_config_selected || return 0
    info "Instalando o comando rice-terminal e os scripts em $RUNTIME_COPY."

    install_file "$MODULE_DIR/bin/rice-terminal" "$RUNTIME_COPY/bin/rice-terminal" 0755

    local file relative
    while IFS= read -r -d '' file; do
        relative="${file#"$MODULE_DIR"/}"
        local mode=0644
        [[ -x "$file" ]] && mode=0755
        install_file "$file" "$RUNTIME_COPY/$relative" "$mode"
    done < <(find "$MODULE_DIR/scripts/panel" "$MODULE_DIR/scripts/automation" "$MODULE_DIR/scripts/utilities" "$MODULE_DIR/scripts/benchmarks" "$MODULE_DIR/scripts/pickers" "$MODULE_DIR/kitty/sessions" "$MODULE_DIR/kitty/profiles" "$MODULE_DIR/tests/fixtures" "$MODULE_DIR/experience" -type f ! -path '*/__pycache__/*' ! -name '*.pyc' -print0 | sort -z)
    install_file "$MODULE_DIR/justfile" "$RUNTIME_COPY/justfile"
    install_file "$MODULE_DIR/kitty/quick-access-terminal.conf" "$RUNTIME_COPY/kitty/quick-access-terminal.conf"
    install_file "$MODULE_DIR/scripts/validate-kitty.py" "$RUNTIME_COPY/scripts/validate-kitty.py" 0755

    install_command_link
}

install_experience() {
    # A experiência Deep Atlantic é aplicada quando a instalação inclui o
    # Kitty e o shell. Instalações limitadas a outros componentes não a aplicam.
    [[ "$DO_KITTY" -eq 1 && "$DO_SHELL" -eq 1 ]] || return 0
    [[ -f "$MODULE_DIR/experience/deploy.py" ]] || return 0
    info "Aplicando a experiência Deep Atlantic a partir de $MODULE_DIR/experience/deploy.py."
    if [[ "$DRY_RUN" -eq 1 ]]; then
        python3 "$MODULE_DIR/experience/deploy.py" --dry-run || {
            fail "O plano da experiência Deep Atlantic falhou."
            FAILURES=$((FAILURES + 1))
        }
    else
        python3 "$MODULE_DIR/experience/deploy.py" || {
            fail "A aplicação da experiência Deep Atlantic falhou."
            FAILURES=$((FAILURES + 1))
        }
    fi
}

install_command_link() {
    local link="$BIN_HOME/rice-terminal"
    local target="$RUNTIME_COPY/bin/rice-terminal"
    if [[ -L "$link" && "$(readlink -- "$link")" == "$target" ]]; then
        ok "Sem alteração: $link"
        if ! recorded_checksum "$link" >/dev/null 2>&1; then
            [[ "$DRY_RUN" -eq 1 ]] || record_installed_file "$link" link present
        fi
        return 0
    fi
    if [[ -e "$link" || -L "$link" ]]; then
        if ! recorded_checksum "$link" >/dev/null 2>&1; then
            warn "Preservado porque já existia e não foi criado pelo módulo: $link"
            warn "Use o comando em: $target"
            return 0
        fi
        if modified_after_install "$link"; then
            warn "Preservado porque foi modificado depois da instalação: $link"
            return 0
        fi
    fi
    if [[ "$DRY_RUN" -eq 1 ]]; then
        plan "Criar link $link -> $target"
        CHANGES=$((CHANGES + 1))
        return 0
    fi
    local previous=absent
    if [[ -e "$link" || -L "$link" ]]; then
        previous=present
        backup_existing "$link"
        rm -- "$link"
    else
        backup_existing "$link"
    fi
    mkdir -p -- "$BIN_HOME"
    ln -s -- "$target" "$link"
    record_installed_file "$link" link "$previous"
    CHANGES=$((CHANGES + 1))
    ok "Link criado: $link -> $target"
    case ":$PATH:" in
        *":$BIN_HOME:"*) ;;
        *) warn "$BIN_HOME não está no PATH. Adicione esse diretório ao PATH para chamar rice-terminal pelo nome." ;;
    esac
}

install_cava_config() {
    [[ "$DO_VISUAL" -eq 1 ]] || return 0
    local conf="$CONFIG_HOME/cava/config"
    info "Verificando o CAVA sem alterar sua aparência."

    if command -v pipewire >/dev/null 2>&1 && { systemctl --user is-active --quiet pipewire 2>/dev/null || pgrep -u "$(id -u)" -x pipewire >/dev/null 2>&1; }; then
        info "PipeWire está ativo. O CAVA usa a detecção automática da entrada de áudio."
    elif command -v pactl >/dev/null 2>&1 && pactl info >/dev/null 2>&1; then
        info "Servidor compatível com PulseAudio disponível para a entrada de áudio do CAVA."
    else
        warn "PipeWire e PulseAudio não responderam. O CAVA pode não capturar áudio."
    fi

    if [[ -e "$conf" || -L "$conf" ]]; then
        ok "Configuração existente do CAVA preservada: $conf"
        return 0
    fi

    # Sem configuração anterior, cria somente a seleção automática da entrada.
    # Nenhuma cor, gradiente ou opção de aparência é definida.
    local temporary
    temporary="$(mktemp)"
    cat >"$temporary" <<'EOF'
# Configuração funcional do CAVA criada pelo módulo de terminal do RICE.
# Define apenas a entrada de áudio. A aparência permanece a padrão do CAVA.

[input]
method = pipewire
source = auto
EOF
    if ! command -v pipewire >/dev/null 2>&1; then
        sed -i 's/^method = pipewire$/method = pulse/' "$temporary"
    fi
    install_file "$temporary" "$conf"
    rm -f -- "$temporary"
}

install_shell_config() {
    [[ "$DO_SHELL" -eq 1 ]] || return 0

    local shells shell_name
    shells="$(selected_shells)"
    info "Shell de login: $(login_shell). Integração complementar selecionada: ${shells//$'\n'/, }."
    info "O shell padrão do usuário não será alterado."

    while IFS= read -r shell_name; do
        [[ -n "$shell_name" ]] || continue
        case "$shell_name" in
            fish)
                if ! command -v fish >/dev/null 2>&1; then
                    warn "Fish não está instalado. A integração do Fish foi ignorada."
                    continue
                fi
                install_file "$MODULE_DIR/shell/fish/conf.d/rice-terminal.fish" "$CONFIG_HOME/fish/conf.d/rice-terminal.fish"
                install_file "$MODULE_DIR/shell/fish/completions/bat.fish" "$CONFIG_HOME/fish/completions/bat.fish"
                install_file "$MODULE_DIR/shell/fish/completions/fdfind.fish" "$CONFIG_HOME/fish/completions/fdfind.fish"
                ;;
            bash)
                if ! command -v bash >/dev/null 2>&1; then
                    warn "Bash não está instalado. A integração do Bash foi ignorada."
                    continue
                fi
                install_file "$MODULE_DIR/shell/bash/rice-terminal.bash" "$CONFIG_HOME/rice-terminal/bash/rice-terminal.bash"
                install_rc_block "$HOME/.bashrc" '[ -r "${XDG_CONFIG_HOME:-$HOME/.config}/rice-terminal/bash/rice-terminal.bash" ] && . "${XDG_CONFIG_HOME:-$HOME/.config}/rice-terminal/bash/rice-terminal.bash"'
                ;;
            zsh)
                if ! command -v zsh >/dev/null 2>&1; then
                    warn "Zsh não está instalado. A integração do Zsh foi ignorada."
                    continue
                fi
                install_file "$MODULE_DIR/shell/zsh/rice-terminal.zsh" "$CONFIG_HOME/rice-terminal/zsh/rice-terminal.zsh"
                install_rc_block "$HOME/.zshrc" '[ -r "${XDG_CONFIG_HOME:-$HOME/.config}/rice-terminal/zsh/rice-terminal.zsh" ] && . "${XDG_CONFIG_HOME:-$HOME/.config}/rice-terminal/zsh/rice-terminal.zsh"'
                ;;
            *)
                warn "Shell $shell_name não possui integração complementar neste módulo. Bash, Zsh e Fish são suportados."
                ;;
        esac
    done <<<"$shells"
}

stage_kitty_config() {
    local stage="$1"
    mkdir -p -- "$stage/modules"
    cp -- "$MODULE_DIR/kitty/kitty.conf" "$stage/kitty.conf"
    cp -- "$MODULE_DIR"/kitty/modules/*.conf "$stage/modules/"
    cp -- "$MODULE_DIR/assets/palette.conf" "$stage/palette.conf"
}

validate_kitty_file() {
    local config="$1"
    if ! command -v kitty >/dev/null 2>&1; then
        warn "Kitty não está instalado; a validação da configuração do Kitty não foi executada."
        return 0
    fi
    # O módulo Python do Kitty pertence ao interpretador embutido do Kitty.
    # O Python do sistema não consegue importá-lo.
    if kitty +runpy 'import runpy, sys
script = sys.argv[1]
sys.argv = ["validate-kitty.py", sys.argv[2]]
runpy.run_path(script, run_name="__main__")' "$MODULE_DIR/scripts/validate-kitty.py" "$config"; then
        return 0
    fi
    fail "A validação da configuração do Kitty falhou: $config"
    return 1
}

validate_repository() {
    local stage
    stage="$(mktemp -d)"
    stage_kitty_config "$stage"
    local status=0
    validate_kitty_file "$stage/kitty.conf" || status=1
    rm -rf -- "$stage"

    validate_kitty_file "$MODULE_DIR/kitty/rice/kitty.conf" || status=1
    validate_kitty_file "$MODULE_DIR/kitty/profiles/remote-control.conf" || status=1

    local session
    for session in "$MODULE_DIR"/kitty/sessions/*.conf; do
        if kitty +runpy 'import sys
from pathlib import Path
from kitty.config import load_config
from kitty.session import parse_session
opts = load_config()
items = list(parse_session(Path(sys.argv[1]).read_text(), opts))
if not items:
    raise SystemExit("sessão vazia")
print(f"OK: sessão analisada pelo Kitty: {sys.argv[1]} ({len(items)} janelas de sistema)")' "$session"; then
            :
        else
            fail "Sessão inválida: $session"
            status=1
        fi
    done

    local script
    while IFS= read -r -d '' script; do
        bash -n "$script" || { fail "Sintaxe inválida: $script"; status=1; }
    done < <(find "$MODULE_DIR/bin" "$MODULE_DIR/scripts" -type f -name '*.sh' -print0; printf '%s\0' "$MODULE_DIR/bin/rice-terminal" "$MODULE_DIR/uninstall.sh")

    bash -n "$MODULE_DIR/install.sh" || status=1
    bash -n "$MODULE_DIR/shell/bash/rice-terminal.bash" || status=1
    if command -v zsh >/dev/null 2>&1; then
        zsh -n "$MODULE_DIR/shell/zsh/rice-terminal.zsh" || status=1
    fi
    if command -v fish >/dev/null 2>&1; then
        fish --no-execute "$MODULE_DIR/shell/fish/conf.d/rice-terminal.fish" || status=1
        fish --no-execute "$MODULE_DIR/shell/fish/completions/bat.fish" || status=1
        fish --no-execute "$MODULE_DIR/shell/fish/completions/fdfind.fish" || status=1
    fi
    python3 - "$MODULE_DIR/cava/config" <<'PY' || status=1
import configparser
import sys
parser = configparser.ConfigParser()
with open(sys.argv[1], encoding="utf-8") as handle:
    parser.read_file(handle)
required = {"general", "input", "output", "color", "smoothing"}
missing = required.difference(parser.sections())
if missing:
    print("FALHA: seções ausentes no CAVA: " + ", ".join(sorted(missing)))
    raise SystemExit(1)
if parser.get("output", "method") != "noncurses":
    print("FALHA: a saída do CAVA deve ser noncurses para uso no terminal.")
    raise SystemExit(1)
print(f"OK: configuração do CAVA válida: {sys.argv[1]}")
PY

    if [[ "$status" -eq 0 ]]; then
        ok "Validação dos arquivos do repositório concluída."
    else
        fail "A validação dos arquivos do repositório encontrou problemas."
    fi
    return "$status"
}

validate_installed() {
    [[ "$DRY_RUN" -eq 0 ]] || {
        info "Dry-run: validação da configuração do Kitty no repositório."
        validate_repository || true
        return 0
    }

    if [[ "$DO_KITTY" -eq 1 && -f "$CONFIG_HOME/kitty/kitty.conf" ]]; then
        validate_kitty_file "$CONFIG_HOME/kitty/kitty.conf" || true
    fi

    if [[ "$DO_SHELL" -eq 1 ]] && command -v fish >/dev/null 2>&1; then
        local fish_file
        for fish_file in \
            "$CONFIG_HOME/fish/conf.d/rice-terminal.fish" \
            "$CONFIG_HOME/fish/completions/bat.fish" \
            "$CONFIG_HOME/fish/completions/fdfind.fish"; do
            if [[ -f "$fish_file" ]]; then
                if fish --no-execute "$fish_file"; then
                    ok "Sintaxe do Fish válida: $fish_file"
                else
                    fail "Sintaxe do Fish inválida: $fish_file"
                fi
            fi
        done
    fi

    if [[ "$DO_VISUAL" -eq 1 && -f "$CONFIG_HOME/cava/config" ]]; then
        if python3 -c 'import configparser,sys; p=configparser.ConfigParser(); p.read(sys.argv[1]); sys.exit(0 if p.sections() and "input" in p.sections() else 1)' "$CONFIG_HOME/cava/config"; then
            ok "Configuração do CAVA válida: $CONFIG_HOME/cava/config"
        else
            fail "Configuração do CAVA inválida: $CONFIG_HOME/cava/config"
        fi
    fi

    local command_name
    for command_name in kitty cava cbonsai cmatrix fastfetch btop eza batcat fzf zoxide rg fdfind tree jq yq; do
        if [[ "$DO_KITTY" -eq 0 && "$command_name" == "kitty" ]]; then
            continue
        fi
        if command_exists "$command_name"; then
            ok "Comando disponível: $command_name"
        elif [[ "$NO_PACKAGES" -eq 1 || "$DRY_RUN" -eq 1 ]]; then
            warn "Comando ainda indisponível: $command_name"
        else
            case "$command_name" in
                kitty) [[ "$DO_KITTY" -eq 1 ]] && warn "Comando indisponível: $command_name" ;;
                cava|cbonsai|cmatrix) [[ "$DO_VISUAL" -eq 1 ]] && warn "Comando indisponível: $command_name" ;;
                *) [[ "$DO_CLI" -eq 1 ]] && warn "Comando indisponível: $command_name" ;;
            esac
        fi
    done
    if [[ "$DO_CLI" -eq 1 ]]; then
        if command_exists tldr; then
            ok "Comando disponível: tldr"
        else
            warn "Comando indisponível: tldr"
        fi
    fi
}

list_backups() {
    if [[ ! -d "$BACKUP_ROOT" ]]; then
        printf 'Nenhum backup encontrado em %s\n' "$BACKUP_ROOT"
    else
        printf 'Backups em %s:\n' "$BACKUP_ROOT"
        find "$BACKUP_ROOT" -mindepth 1 -maxdepth 1 -type d -printf '  %f\n' | sort
    fi
    if [[ -f "$ORIGINAL_ROOT/entries.tsv" ]]; then
        printf 'Estado anterior ao módulo: %s\n' "$ORIGINAL_ROOT"
    else
        printf 'Estado anterior ao módulo ainda não registrado.\n'
    fi
}

restore_entry() {
    local destination="$1"
    local saved="$2"
    local state="$3"

    if [[ "$state" == "absent" ]]; then
        if [[ -e "$destination" || -L "$destination" ]]; then
            if [[ "$DRY_RUN" -eq 1 ]]; then
                plan "Remover arquivo criado pelo módulo: $destination"
            else
                backup_existing "$destination"
                if [[ -d "$destination" && ! -L "$destination" ]]; then
                    warn "O destino é um diretório e não foi removido: $destination"
                else
                    rm -- "$destination"
                    ok "Removido arquivo criado pelo módulo: $destination"
                fi
            fi
            CHANGES=$((CHANGES + 1))
        else
            ok "Já ausente: $destination"
        fi
        return 0
    fi

    if [[ ! -e "$saved" && ! -L "$saved" ]]; then
        fail "Cópia de backup ausente para $destination: $saved"
        return 0
    fi

    if [[ -f "$destination" && ! -L "$destination" && -f "$saved" && ! -L "$saved" ]] && cmp -s -- "$saved" "$destination"; then
        ok "Já restaurado: $destination"
        return 0
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        plan "Restaurar $destination a partir de $saved"
        CHANGES=$((CHANGES + 1))
        return 0
    fi

    backup_existing "$destination"
    mkdir -p -- "$(dirname -- "$destination")"
    if [[ -e "$destination" || -L "$destination" ]]; then
        if [[ -d "$destination" && ! -L "$destination" ]]; then
            fail "O destino é um diretório e não foi substituído: $destination"
            return 0
        fi
        rm -- "$destination"
    fi
    cp -a -- "$saved" "$destination"
    CHANGES=$((CHANGES + 1))
    ok "Restaurado: $destination"
}

run_restore() {
    local source_dir manifest
    case "$RESTORE_TARGET" in
        original)
            source_dir="$ORIGINAL_ROOT"
            manifest="$ORIGINAL_ROOT/entries.tsv"
            ;;
        latest|"")
            if [[ -d "$BACKUP_ROOT" ]]; then
                source_dir="$(find "$BACKUP_ROOT" -mindepth 1 -maxdepth 1 -type d -printf '%p\n' | sort | tail -n 1)"
            else
                source_dir=""
            fi
            [[ -n "$source_dir" ]] || die "Nenhum backup encontrado em $BACKUP_ROOT."
            manifest="$source_dir/manifest.tsv"
            ;;
        *)
            source_dir="$RESTORE_TARGET"
            if [[ -f "$source_dir/entries.tsv" ]]; then
                manifest="$source_dir/entries.tsv"
            else
                manifest="$source_dir/manifest.tsv"
            fi
            ;;
    esac

    [[ -f "$manifest" ]] || die "Manifesto de backup não encontrado: $manifest"
    info "Restaurando a partir de: $source_dir"
    if [[ "$DRY_RUN" -eq 1 ]]; then
        info "Dry-run: nenhum arquivo será restaurado."
    fi

    # A restauração também guarda o estado atual. Para não confundir o backup
    # escolhido com o backup criado durante a própria restauração, as entradas
    # são lidas antes de qualquer alteração.
    local snapshot
    snapshot="$(mktemp)"
    cp -- "$manifest" "$snapshot"

    local action destination key state

    if [[ "$manifest" == */entries.tsv ]]; then
        while IFS=$'\t' read -r destination key state; do
            [[ -n "${destination:-}" ]] || continue
            restore_entry "$destination" "$source_dir/files/$key" "$state"
        done <"$snapshot"
    else
        while IFS=$'\t' read -r action destination key state; do
            [[ -n "${destination:-}" ]] || continue
            restore_entry "$destination" "$source_dir/files/$key" "$state"
        done <"$snapshot"
    fi
    rm -f -- "$snapshot"

    if [[ -n "$BACKUP_DIR" && "$DRY_RUN" -eq 0 ]]; then
        info "O estado anterior à restauração foi salvo em: $BACKUP_DIR"
    fi
}

uninstall_optional() {
    if [[ ! -f "$PACKAGE_RECORD" ]]; then
        info "Nenhum pacote instalado por este módulo foi registrado. Nada será removido."
        return 0
    fi

    local -a remove=()
    local package group installed_at
    while IFS=$'\t' read -r package group installed_at; do
        [[ "$group" == "optional" ]] || continue
        if package_installed "$package"; then
            remove+=("$package")
        fi
    done <"$PACKAGE_RECORD"

    if [[ ${#remove[@]} -eq 0 ]]; then
        info "Nenhum pacote opcional instalado por este módulo está presente."
        return 0
    fi

    if [[ "$DRY_RUN" -eq 1 ]]; then
        plan "Remover pacotes opcionais instalados por este módulo: ${remove[*]}"
        plan "Comando: sudo apt-get remove -y ${remove[*]}"
        return 0
    fi

    info "Removendo pacotes opcionais instalados por este módulo: ${remove[*]}"
    if sudo apt-get remove -y "${remove[@]}"; then
        ok "Pacotes opcionais removidos: ${remove[*]}"
    else
        fail "A remoção dos pacotes opcionais falhou."
    fi
}

main() {
    load_manifests
    parse_args "$@"

    if [[ "$ACTION" == "list" ]]; then
        list_modules
        exit 0
    fi

    check_environment

    case "$ACTION" in
        list-backups)
            list_backups
            exit 0
            ;;
        validate)
            validate_repository
            exit $?
            ;;
        restore)
            run_restore
            if [[ "$FAILURES" -gt 0 ]]; then
                exit 1
            fi
            ok "Restauração concluída. Alterações: $CHANGES."
            exit 0
            ;;
        uninstall-optional)
            uninstall_optional
            if [[ "$FAILURES" -gt 0 ]]; then
                exit 1
            fi
            exit 0
            ;;
    esac

    if [[ "$DRY_RUN" -eq 1 ]]; then
        info "Modo dry-run: nenhuma alteração será feita no sistema."
    fi

    if [[ "$DRY_RUN" -eq 0 ]]; then
        mkdir -p -- "$STATE_HOME"
        exec 9>"$STATE_HOME/install.lock"
        if command -v flock >/dev/null 2>&1; then
            flock -n 9 || die "Outra execução do instalador está em andamento."
        fi
    fi

    info "Módulo: $MODULE_DIR"
    info "Componentes: kitty=$DO_KITTY cli=$DO_CLI visual=$DO_VISUAL shell=$DO_SHELL kittens=$DO_KITTENS panels=$DO_PANELS automation=$DO_AUTOMATION sessions=$DO_SESSIONS opcional=$([[ "$WITH_OPTIONAL" -eq 1 ]] && echo 1 || echo 0)"

    install_packages || true
    install_kitty_config
    install_runtime
    install_cava_config
    install_shell_config
    install_experience
    validate_installed

    if [[ "$DRY_RUN" -eq 1 ]]; then
        info "Dry-run concluído. Alterações previstas em arquivos: $CHANGES."
    elif [[ "$CHANGES" -eq 0 ]]; then
        ok "Nenhum arquivo precisou ser alterado."
    else
        ok "Instalação concluída. Arquivos alterados: $CHANGES."
    fi

    if [[ -n "$BACKUP_DIR" ]]; then
        info "Backup: $BACKUP_DIR"
        info "Para restaurar este backup: $MODULE_DIR/install.sh --restore \"$BACKUP_DIR\""
    fi
    if [[ -f "$ORIGINAL_ROOT/entries.tsv" ]]; then
        info "Para voltar ao estado anterior ao módulo: $MODULE_DIR/install.sh --restore original"
    fi

    if [[ "$FAILURES" -gt 0 ]]; then
        fail "O processo terminou com $FAILURES erro(s). Consulte as mensagens acima."
        exit 1
    fi
}

main "$@"
