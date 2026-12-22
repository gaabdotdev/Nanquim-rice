# RICE — experiência do Fish: prompt, histórico, navegação e títulos.
# O nome começa com zz para ser carregado depois dos outros arquivos de conf.d.
# O shell padrão do usuário não é alterado.

status is-interactive; or exit 0

set -l __rice_config "$HOME/.config"
if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"
    set __rice_config "$XDG_CONFIG_HOME"
end

# ---------------------------------------------------------------------------
# Ambiente
# ---------------------------------------------------------------------------
if test -r "$__rice_config/starship/starship.toml"
    set -gx STARSHIP_CONFIG "$__rice_config/starship/starship.toml"
end

if test -r "$__rice_config/fzf/config"
    set -gx FZF_DEFAULT_OPTS_FILE "$__rice_config/fzf/config"
end

set -gx BAT_THEME ansi

# Cores da edição de linha do Fish, alinhadas ao Deep Atlantic.
set -g fish_color_normal D6E1E5
set -g fish_color_command 83D6C3
set -g fish_color_keyword 85BBD5
set -g fish_color_param D6E1E5
set -g fish_color_quote A5C995
set -g fish_color_redirection 85BBD5
set -g fish_color_end 85BBD5
set -g fish_color_error E17E83
set -g fish_color_comment 82949C
set -g fish_color_autosuggestion 82949C
set -g fish_color_selection --background=29414A
set -g fish_color_search_match --background=29414A
set -g fish_color_operator 85BBD5
set -g fish_color_escape E5BF7A
set -g fish_color_cwd 85BBD5
set -g fish_color_valid_path --underline
set -g fish_pager_color_prefix 83D6C3 --bold
set -g fish_pager_color_completion D6E1E5
set -g fish_pager_color_description 82949C
set -g fish_pager_color_progress 85BBD5
set -g fish_pager_color_selected_background --background=29414A

# ---------------------------------------------------------------------------
# Starship e prompt transitório
# ---------------------------------------------------------------------------
if type -q starship
    starship init fish | source
    if functions -q enable_transience
        enable_transience
    end

    # Representação compacta do prompt anterior depois da execução.
    function starship_transient_prompt_func
        if test "$argv" != ""
            for arg in $argv
                if string match -q -- '--status=*' $arg
                    set -l code (string replace -- '--status=' '' $arg)
                    if test "$code" != 0
                        set_color E17E83
                        printf '✗ ❯ '
                        set_color normal
                        return
                    end
                end
            end
        end
        set_color 83D6C3
        printf '❯ '
        set_color normal
    end

    function starship_transient_rprompt_func
    end
end

# ---------------------------------------------------------------------------
# Atuin: histórico local. Ctrl+R abre a busca.
# A seta para cima continua com o comportamento do Fish.
# ---------------------------------------------------------------------------
if type -q atuin
    atuin init fish --disable-up-arrow | source
end

# ---------------------------------------------------------------------------
# Mise por shims: seleciona versões do projeto sem hooks a cada prompt.
# ---------------------------------------------------------------------------
if type -q mise
    set -gx PATH "$HOME/.local/share/mise/shims" $PATH
end

# ---------------------------------------------------------------------------
# Zoxide
# A configuração existente inicializa: zoxide init --cmd cd fish
# Isso mantém cd e disponibiliza z e zi. Não inicializar novamente.
# ---------------------------------------------------------------------------
if type -q zoxide
    if not functions -q z; and not functions -q __zoxide_z
        zoxide init fish | source
    end
end

# ---------------------------------------------------------------------------
# Abreviações editáveis
# ---------------------------------------------------------------------------
set -l __rice_abbr_file "$__rice_config/rice-terminal/abbreviations.conf"
if test -r "$__rice_abbr_file"
    while read -l __rice_name __rice_expansion
        test -z "$__rice_name"; and continue
        string match -q '#*' -- $__rice_name; and continue
        if not abbr --query $__rice_name
            abbr -a --position command -- $__rice_name $__rice_expansion
        end
    end < "$__rice_abbr_file"
end
set -e __rice_abbr_file

# ---------------------------------------------------------------------------
# Títulos dinâmicos
# ---------------------------------------------------------------------------
function __rice_context_name --description 'Nome de contexto do diretório atual'
    set -l path (string lower -- "$PWD")
    set -l base (basename -- "$PWD")

    if set -q SSH_CONNECTION; or set -q SSH_TTY
        printf '%s' (hostname -s 2>/dev/null; or hostname)
        return
    end

    switch $path
        case '*/rice' '*/rice/*'
            printf 'RICE'
            return
        case '*evolveloop*'
            printf 'EVOLVELOOP'
            return
        case '*homelab*'
            printf 'HOMELAB'
            return
        case '*ai-lab*' '*ailab*'
            printf 'AI LAB'
            return
    end

    if test "$PWD" = "$HOME"
        printf 'HOME'
    else if test -n "$base"
        printf '%s' (string upper -- "$base")
    else
        printf 'TERMINAL'
    end
end

# O Fish escreve o título a partir de fish_title depois dos eventos de prompt.
# Por isso o título de contexto é definido nessa função. A função padrão
# do Fish mostrava o diretório abreviado, como ~/D/g/RICE.
function fish_title --description 'Título da janela com o contexto do RICE'
    set -l title (__rice_context_name)
    if set -q RICE_SESSION; and test -n "$RICE_SESSION"
        set -l session (string upper -- "$RICE_SESSION")
        if test "$session" != "$title"
            set title "$session · $title"
        end
    end

    set -l command
    if set -q argv[1]; and test -n "$argv[1]"
        set command $argv[1]
    else
        set command (status current-command)
    end
    # O Fish pode informar o próprio nome com espaço no final, como "fish ".
    set command (string trim -- "$command")
    if test -n "$command"
        set -l cmd (string split -m 1 ' ' -- "$command")[1]
        set cmd (basename -- "$cmd")
        if test "$cmd" != fish
            set title "$title · $cmd"
        end
    end
    printf '%s\n' "$title"
end

# ---------------------------------------------------------------------------
# Completions complementares do Carapace.
# ---------------------------------------------------------------------------
if test -r "$__rice_config/fish/completions/rice-carapace.fish"
    source "$__rice_config/fish/completions/rice-carapace.fish"
end

# ---------------------------------------------------------------------------
# Pickers. As funções ficam em functions/ e são carregadas sob demanda.
# ---------------------------------------------------------------------------
set -e __rice_config
