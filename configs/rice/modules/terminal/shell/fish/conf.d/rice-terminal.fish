# RICE — módulo de terminal: integração complementar do Fish.
# O Fish carrega ~/.config/fish/conf.d/*.fish antes de config.fish.
# Definições feitas depois, em config.fish, prevalecem sobre estas.
# Este arquivo não altera o shell padrão.

status is-interactive; or exit 0

# ---------------------------------------------------------------------------
# FZF
# Ctrl+R: histórico. Ctrl+T: arquivos. Alt+C: diretórios.
# A função fzf_key_bindings é fornecida pelo pacote fzf do Debian.
# ---------------------------------------------------------------------------
if type -q fzf
    if functions -q fzf_key_bindings
        fzf_key_bindings
    else if test -r "$HOME/.fzf/shell/key-bindings.fish"
        source "$HOME/.fzf/shell/key-bindings.fish"
    end

    if test -r "$HOME/.fzf/shell/completion.fish"
        source "$HOME/.fzf/shell/completion.fish"
    else if test -r /usr/share/doc/fzf/examples/completion.fish
        source /usr/share/doc/fzf/examples/completion.fish
    end

    if type -q fd
        set -q FZF_DEFAULT_COMMAND
        or set -gx FZF_DEFAULT_COMMAND 'fd --type f --hidden --follow --exclude .git'
        set -q FZF_CTRL_T_COMMAND
        or set -gx FZF_CTRL_T_COMMAND "$FZF_DEFAULT_COMMAND"
    else if type -q fdfind
        set -q FZF_DEFAULT_COMMAND
        or set -gx FZF_DEFAULT_COMMAND 'fdfind --type f --hidden --follow --exclude .git'
        set -q FZF_CTRL_T_COMMAND
        or set -gx FZF_CTRL_T_COMMAND "$FZF_DEFAULT_COMMAND"
    end

    if type -q bat
        set -q FZF_CTRL_T_OPTS
        or set -gx FZF_CTRL_T_OPTS "--preview 'bat --color=always --style=numbers --line-range=:300 {}'"
    else if type -q batcat
        set -q FZF_CTRL_T_OPTS
        or set -gx FZF_CTRL_T_OPTS "--preview 'batcat --color=always --style=numbers --line-range=:300 {}'"
    end
end

# ---------------------------------------------------------------------------
# Zoxide
# Se config.fish já inicializa o zoxide, não inicializar de novo aqui.
# A inicialização existente usa: zoxide init --cmd cd fish
# ---------------------------------------------------------------------------
if type -q zoxide
    set -l __rice_zoxide_configured 0
    if test -r "$HOME/.config/fish/config.fish"
        if string match -q '*zoxide init*' (string join \n <"$HOME/.config/fish/config.fish")
            set __rice_zoxide_configured 1
        end
    end
    if test "$__rice_zoxide_configured" -eq 0; and not functions -q __zoxide_z
        zoxide init fish | source
    end
    set -e __rice_zoxide_configured
end

# ---------------------------------------------------------------------------
# Aliases
# Os mesmos formatos já usados em ~/.config/fish/config.fish.
# Só são definidos quando o nome ainda não existe como função ou alias.
# Os comandos originais continuam disponíveis com:
#   command ls
#   command cat
# ---------------------------------------------------------------------------
if type -q eza
    functions -q ls; or alias ls 'eza --icons --group-directories-first'
    functions -q ll; or alias ll 'eza --icons --group-directories-first -la --git'
    functions -q la; or alias la 'eza --icons --group-directories-first -la --git'
    functions -q lt; or alias lt 'eza --icons --group-directories-first --tree --level=2'
end

if type -q bat
    functions -q cat; or alias cat 'bat --paging=never'
else if type -q batcat
    functions -q cat; or alias cat 'batcat --paging=never'
end

# Sugestões vindas do histórico são nativas do Fish.
# As completions dos comandos instalados são carregadas pelos diretórios
# de completions do Fish e pelos arquivos em completions/.

# ---------------------------------------------------------------------------
# Seleção de arquivos
# O kitten choose-files existe a partir do Kitty 0.45.0. No Kitty 0.41.1,
# rice-terminal choose usa o fzf.
# Ctrl+Alt+F insere os arquivos selecionados na linha de comando.
# Ctrl+Alt+D insere os diretórios selecionados.
# ---------------------------------------------------------------------------
function rice-choose-insert --description 'Insere no prompt os caminhos selecionados'
    set -l mode files
    if test (count $argv) -gt 0
        set mode $argv[1]
    end
    if not type -q rice-terminal
        echo 'rice-terminal não está no PATH.' >&2
        return 1
    end
    set -l selected (rice-terminal choose $mode --multi)
    if test (count $selected) -eq 0
        commandline -f repaint
        return 0
    end
    set -l quoted
    for item in $selected
        set -a quoted (string escape -- $item)
    end
    set -l current (commandline)
    if test -n "$current"; and not string match -q '* ' -- "$current"
        commandline -i ' '
    end
    commandline -i (string join ' ' -- $quoted)
    commandline -f repaint
end

function rice-choose-files --description 'Seleciona arquivos e insere no prompt'
    rice-choose-insert files
end

function rice-choose-dirs --description 'Seleciona diretórios e insere no prompt'
    rice-choose-insert dirs
end

if not bind \e\cf >/dev/null 2>&1
    bind \e\cf rice-choose-files
end
if not bind \e\cd >/dev/null 2>&1
    bind \e\cd rice-choose-dirs
end

# Comparação de alterações do Git com kitten diff, sem alterar ~/.gitconfig.
function rice-git-diff --description 'Mostra alterações do Git com kitten diff'
    rice-terminal diff -- $argv
end
