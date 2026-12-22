# RICE — módulo de terminal: integração complementar do Zsh.
# Carregado por um bloco marcado em ~/.zshrc somente quando a integração
# do Zsh é solicitada. Não substitui o restante de ~/.zshrc.

[[ -o interactive ]] || return 0

# Sistema nativo de completions do Zsh.
# O pacote zsh-completions não possui candidato nos repositórios habilitados
# do Debian 13 observado neste diagnóstico. compinit usa as completions
# distribuídas com o Zsh e as completions dos programas instalados.
if ! whence -w compdef >/dev/null 2>&1; then
    autoload -Uz compinit
    if [[ -d "$HOME/.config/zsh" ]]; then
        compinit -d "$HOME/.config/zsh/zcompdump"
    else
        compinit
    fi
fi

# A integração do Kitty com o Zsh é injetada pelo próprio Kitty.

# FZF, se os atalhos ainda não estiverem definidos.
if command -v fzf >/dev/null 2>&1 && (( ! ${+functions[fzf-history-widget]} )); then
    if [[ -r "$HOME/.fzf/shell/key-bindings.zsh" ]]; then
        source "$HOME/.fzf/shell/key-bindings.zsh"
    elif [[ -r /usr/share/doc/fzf/examples/key-bindings.zsh ]]; then
        source /usr/share/doc/fzf/examples/key-bindings.zsh
    fi
    if [[ -r "$HOME/.fzf/shell/completion.zsh" ]]; then
        source "$HOME/.fzf/shell/completion.zsh"
    elif [[ -r /usr/share/doc/fzf/examples/completion.zsh ]]; then
        source /usr/share/doc/fzf/examples/completion.zsh
    fi
fi

if command -v zoxide >/dev/null 2>&1 && (( ! ${+functions[__zoxide_z]} )); then
    eval "$(zoxide init zsh)"
fi

# Sugestões: usa zsh-autosuggestions se o pacote estiver instalado e ainda
# não tiver sido carregado.
if (( ! ${+ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE} )) && [[ -z ${_ZSH_AUTOSUGGEST_BIND_COUNTS:-} ]]; then
    if [[ -r /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh ]]; then
        source /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh
    fi
fi

# Aliases apenas quando o nome ainda não está definido.
# O ~/.zshrc atual já define ls e cat, que são preservados.
if command -v eza >/dev/null 2>&1; then
    if (( ! ${+aliases[ls]} )); then
        alias ls='eza --icons=auto --group-directories-first'
    fi
    if (( ! ${+aliases[ll]} )); then
        alias ll='eza -lah --icons=auto --group-directories-first --git'
    fi
    if (( ! ${+aliases[lt]} )); then
        alias lt='eza --icons=auto --group-directories-first --tree --level=2'
    fi
fi

if (( ! ${+aliases[cat]} )); then
    if command -v bat >/dev/null 2>&1; then
        alias cat='bat --paging=never'
    elif command -v batcat >/dev/null 2>&1; then
        alias cat='batcat --paging=never'
    fi
fi

# ---------------------------------------------------------------------------
# Seleção de arquivos
# O kitten choose-files existe a partir do Kitty 0.45.0. No Kitty 0.41.1,
# rice-terminal choose usa o fzf.
# Ctrl+Alt+F insere os arquivos selecionados na linha de comando.
# Ctrl+Alt+O insere os diretórios selecionados.
# Ctrl+Alt+D permanece com list-choices, o padrão do Zsh.
# ---------------------------------------------------------------------------
rice-choose-insert() {
    local mode="${1:-files}"
    command -v rice-terminal >/dev/null 2>&1 || {
        print -u2 'rice-terminal não está no PATH.'
        return 1
    }
    local selected item quoted=""
    selected="$(rice-terminal choose "$mode" --multi)" || return 0
    [[ -n "$selected" ]] || return 0
    while IFS= read -r item; do
        [[ -n "$item" ]] || continue
        quoted+="${quoted:+ }${(q)item}"
    done <<<"$selected"
    if [[ -n "$BUFFER" && "${BUFFER[-1]}" != " " && $CURSOR -gt 0 ]]; then
        quoted=" $quoted"
    fi
    LBUFFER+="$quoted"
}
rice-choose-files() { rice-choose-insert files; }
rice-choose-dirs() { rice-choose-insert dirs; }

if [[ -z "$(bindkey '^[' 2>/dev/null)" || "$(bindkey '^[\C-f' 2>/dev/null)" == *undefined-key* ]]; then
    zle -N rice-choose-files
    bindkey '^[\C-f' rice-choose-files
fi
if [[ "$(bindkey '^[\C-o' 2>/dev/null)" == *undefined-key* ]]; then
    zle -N rice-choose-dirs
    bindkey '^[\C-o' rice-choose-dirs
fi

rice-git-diff() {
    rice-terminal diff -- "$@"
}
