# RICE — módulo de terminal: integração complementar do Bash.
# Carregado por um bloco marcado em ~/.bashrc somente quando a integração
# do Bash é solicitada. Não substitui o restante de ~/.bashrc.

# Só faz sentido em shells interativos.
case $- in
    *i*) ;;
    *) return ;;
esac

# bash-completion, se ainda não tiver sido carregado.
if ! declare -F _completion_loader >/dev/null 2>&1 && ! type _init_completion >/dev/null 2>&1; then
    if [ -r /usr/share/bash-completion/bash_completion ]; then
        # shellcheck source=/dev/null
        . /usr/share/bash-completion/bash_completion
    elif [ -r /etc/bash_completion ]; then
        # shellcheck source=/dev/null
        . /etc/bash_completion
    fi
fi

# Histórico: preserva tamanhos maiores já definidos pelo usuário.
if [ "${HISTSIZE:-0}" -lt 10000 ] 2>/dev/null; then
    HISTSIZE=10000
fi
if [ "${HISTFILESIZE:-0}" -lt 20000 ] 2>/dev/null; then
    HISTFILESIZE=20000
fi
HISTCONTROL="${HISTCONTROL:-ignoreboth}"
shopt -s histappend
shopt -s checkwinsize

# A integração do Kitty com o Bash é injetada pelo próprio Kitty quando
# shell_integration está enabled. Carregar kitty.bash manualmente não tem efeito.

# FZF, somente se os atalhos ainda não estiverem carregados.
if command -v fzf >/dev/null 2>&1 && ! declare -F __fzf_history__ >/dev/null 2>&1; then
    if [ -r "$HOME/.fzf/shell/key-bindings.bash" ]; then
        # shellcheck source=/dev/null
        . "$HOME/.fzf/shell/key-bindings.bash"
    elif [ -r /usr/share/doc/fzf/examples/key-bindings.bash ]; then
        # shellcheck source=/dev/null
        . /usr/share/doc/fzf/examples/key-bindings.bash
    fi

    if [ -r "$HOME/.fzf/shell/completion.bash" ]; then
        # shellcheck source=/dev/null
        . "$HOME/.fzf/shell/completion.bash"
    elif [ -r /usr/share/doc/fzf/examples/completion.bash ]; then
        # shellcheck source=/dev/null
        . /usr/share/doc/fzf/examples/completion.bash
    fi
fi

if command -v fzf >/dev/null 2>&1; then
    if command -v fd >/dev/null 2>&1; then
        [ -n "${FZF_DEFAULT_COMMAND:-}" ] || export FZF_DEFAULT_COMMAND='fd --type f --hidden --follow --exclude .git'
        [ -n "${FZF_CTRL_T_COMMAND:-}" ] || export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
    elif command -v fdfind >/dev/null 2>&1; then
        [ -n "${FZF_DEFAULT_COMMAND:-}" ] || export FZF_DEFAULT_COMMAND='fdfind --type f --hidden --follow --exclude .git'
        [ -n "${FZF_CTRL_T_COMMAND:-}" ] || export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
    fi
fi

# Zoxide, com os comandos z e zi. Não substitui cd.
if command -v zoxide >/dev/null 2>&1 && ! declare -F __zoxide_z >/dev/null 2>&1; then
    eval "$(zoxide init bash)"
fi

# Aliases apenas quando o nome ainda não está definido.
# O ~/.bashrc atual define alias ls='ls --color=auto', que é preservado.
# ls e cat originais continuam disponíveis com command ls e command cat.
if command -v eza >/dev/null 2>&1; then
    if ! alias ls >/dev/null 2>&1 && ! declare -F ls >/dev/null 2>&1; then
        alias ls='eza --icons=auto --group-directories-first'
    fi
    if ! alias ll >/dev/null 2>&1; then
        alias ll='eza -lah --icons=auto --group-directories-first --git'
    fi
    if ! alias la >/dev/null 2>&1; then
        alias la='eza -a --icons=auto --group-directories-first'
    fi
    if ! alias lt >/dev/null 2>&1; then
        alias lt='eza --icons=auto --group-directories-first --tree --level=2'
    fi
fi

if ! alias cat >/dev/null 2>&1 && ! declare -F cat >/dev/null 2>&1; then
    if command -v bat >/dev/null 2>&1; then
        alias cat='bat --paging=never'
    elif command -v batcat >/dev/null 2>&1; then
        alias cat='batcat --paging=never'
    fi
fi

# Completion de bat para o nome bat, quando o pacote fornece batcat.
if [ -r /usr/share/bash-completion/completions/batcat ] && command -v bat >/dev/null 2>&1; then
    # shellcheck source=/dev/null
    . /usr/share/bash-completion/completions/batcat
    if declare -F _bat >/dev/null 2>&1; then
        complete -F _bat bat
    fi
fi

# ---------------------------------------------------------------------------
# Seleção de arquivos
# O kitten choose-files existe a partir do Kitty 0.45.0. No Kitty 0.41.1,
# rice-terminal choose usa o fzf.
# Ctrl+Alt+F insere os arquivos selecionados na linha de comando.
# Ctrl+Alt+D insere os diretórios selecionados.
# ---------------------------------------------------------------------------
rice_choose_insert() {
    local mode="${1:-files}"
    command -v rice-terminal >/dev/null 2>&1 || {
        printf 'rice-terminal não está no PATH.\n' >&2
        return 1
    }
    local selected item quoted=""
    selected="$(rice-terminal choose "$mode" --multi)" || return 0
    [ -n "$selected" ] || return 0
    while IFS= read -r item; do
        [ -n "$item" ] || continue
        printf -v item '%q' "$item"
        quoted+="${quoted:+ }$item"
    done <<<"$selected"
    if [ -n "$READLINE_LINE" ] && [ "${READLINE_LINE: -1}" != " " ]; then
        quoted=" $quoted"
    fi
    READLINE_LINE="${READLINE_LINE:0:READLINE_POINT}${quoted}${READLINE_LINE:READLINE_POINT}"
    READLINE_POINT=$((READLINE_POINT + ${#quoted}))
}

rice_choose_files() { rice_choose_insert files; }
rice_choose_dirs() { rice_choose_insert dirs; }

if [ -z "$(bind -X 2>/dev/null | grep -F '"\e\C-f"')" ]; then
    bind -x '"\e\C-f": rice_choose_files'
fi
if [ -z "$(bind -X 2>/dev/null | grep -F '"\e\C-d"')" ]; then
    bind -x '"\e\C-d": rice_choose_dirs'
fi

rice_git_diff() {
    rice-terminal diff -- "$@"
}
