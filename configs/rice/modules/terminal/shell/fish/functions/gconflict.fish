function gconflict --description 'Seleciona um arquivo em conflito e insere o comando para abri-lo no editor'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end
    if not git rev-parse --is-inside-work-tree >/dev/null 2>&1
        echo 'Este diretório não é um repositório Git.' >&2
        return 1
    end

    set -l files (git diff --name-only --diff-filter=U)
    if test (count $files) -eq 0
        echo 'Não há arquivos em conflito.'
        return 0
    end

    set -l selected (printf '%s\n' $files | fzf --prompt='conflito ❯ ' \
        --header='Enter insere o comando de edição na linha · Esc cancela · nenhum conflito é resolvido automaticamente' \
        --preview 'git diff --color=always -- {}')
    if test -z "$selected"
        commandline -f repaint
        return 0
    end

    set -l editor nvim
    if not type -q nvim
        if set -q VISUAL; and test -n "$VISUAL"
            set editor $VISUAL
        else if set -q EDITOR; and test -n "$EDITOR"
            set editor $EDITOR
        else
            set editor nano
        end
    end

    set -l command "$editor "(string escape -- "$selected")
    if test -n (commandline)
        commandline -i " $command"
    else
        commandline -r -- "$command"
    end
    commandline -f repaint
end
