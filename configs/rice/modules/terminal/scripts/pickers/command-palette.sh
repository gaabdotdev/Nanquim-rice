#!/usr/bin/env bash
# Menu de comandos do RICE com FZF.
# A seleção executa somente o comando escolhido.
#
# Uso:
#   rice                  abre o menu quando a entrada e a saída são terminais
#   rice-terminal palette
#   rice-terminal palette --list

set -Eeuo pipefail

if command -v rice >/dev/null 2>&1; then
    RICE="$(command -v rice)"
else
    ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../.." && pwd -P)"
    RICE="$ROOT/rice"
fi

entries() {
    cat <<'EOF'
Network	Estado da rede	network status
Network	Diagnóstico da rede	network diagnose
Media	Estado da reprodução	media status
Media	Players disponíveis	media players
Terminal	Estado do terminal	terminal status
Terminal	Diagnóstico do terminal	terminal doctor
Terminal	Atalhos do terminal	terminal shortcuts
Terminal	Sessões do Kitty	terminal session list
Terminal	Benchmark do terminal	terminal benchmark
Terminal	Desempenho do terminal	terminal doctor --performance
System Health	Relatório de saúde do sistema	health report
System Health	Estado da energia	power status
Development	Sessão de desenvolvimento	terminal session development
Development	Receitas do just	terminal recipes
Diagnostics	Diagnóstico unificado	doctor
Diagnostics	Estado geral	status
Diagnostics	Módulos	modules status
Diagnostics	Verificação do deployment	deployment verify
Workspaces	Áreas de trabalho	workspace list
Sessions	Sessão general	terminal session general
Sessions	Sessão development	terminal session development
Sessions	Sessão AI Lab	terminal session ai-lab
Sessions	Sessão homelab	terminal session homelab
Sessions	Sessão media	terminal session media
Security	Auditoria de segurança	security audit
Notifications	Estado das notificações	notifications status
EOF
}

if [[ "${1:-}" == "--list" ]]; then
    entries | awk -F '\t' '{printf "%-16s %-34s rice %s\n", $1, $2, $3}'
    exit 0
fi

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    sed -n '2,8p' "$0"
    exit 0
fi

if ! command -v fzf >/dev/null 2>&1; then
    printf 'fzf não está instalado. Comandos disponíveis:\n' >&2
    entries | awk -F '\t' '{printf "  %-16s %-34s rice %s\n", $1, $2, $3}' >&2
    exit 3
fi

if [[ ! -t 0 || ! -t 1 ]]; then
    printf 'O menu de comandos precisa de um terminal interativo.\n' >&2
    "$RICE" --help
    exit 0
fi

selected="$(entries | awk -F '\t' '{printf "%-16s │ %s\t%s\n", $1, $2, $3}' |
    fzf --delimiter=$'\t' --with-nth=1 --prompt='rice ❯ ' \
        --header='Enter executa o comando selecionado · Esc cancela' \
        --preview 'printf "rice %s\n" {2}' --preview-window=down:3:wrap)" || true

if [[ -z "$selected" ]]; then
    exit 0
fi

command_line="${selected#*$'\t'}"
read -r -a args <<<"$command_line"
exec "$RICE" "${args[@]}"
