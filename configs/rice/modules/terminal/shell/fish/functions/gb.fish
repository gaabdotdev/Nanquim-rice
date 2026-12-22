function gb --description 'Seleciona uma branch Git e insere git switch na linha para revisão'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end
    if not git rev-parse --is-inside-work-tree >/dev/null 2>&1
        echo 'Este diretório não é um repositório Git.' >&2
        return 1
    end

    set -l selected (git branch --all --sort=-committerdate --format='%(refname:short)' | fzf \
        --prompt='branch ❯ ' \
        --header='Enter insere git switch na linha · Esc cancela' \
        --preview 'git log --oneline --decorate -n 12 {}')
    if test -z "$selected"
        commandline -f repaint
        return 0
    end

    set selected (string replace -r '^remotes/' '' -- "$selected")
    set -l command "git switch "(string escape -- "$selected")
    if string match -q 'origin/*' -- "$selected"
        set -l local_name (string replace -r '^origin/' '' -- "$selected")
        set command "git switch "(string escape -- "$local_name")
    end

    if test -n (commandline)
        commandline -i " $command"
    else
        commandline -r -- "$command"
    end
    commandline -f repaint
end
