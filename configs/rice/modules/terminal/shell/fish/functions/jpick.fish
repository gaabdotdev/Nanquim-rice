function jpick --description 'Seleciona uma receita do just e insere o comando na linha'
    if not type -q just
        echo 'just não está instalado.' >&2
        return 1
    end
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end

    set -l recipes (just --summary 2>/dev/null)
    if test (count $recipes) -eq 0
        echo 'Nenhuma receita encontrada. Crie um justfile no projeto.' >&2
        return 1
    end
    set -l selected (printf '%s\n' $recipes | string split ' ' | fzf --prompt='just ❯ ' --header='Enter insere o comando · Esc cancela' --preview 'just --show {}')
    test -n "$selected"; or return 0
    set -l command "just "(string escape -- "$selected")
    if test -n (commandline)
        commandline -i " $command"
    else
        commandline -r -- "$command"
    end
    commandline -f repaint
end
