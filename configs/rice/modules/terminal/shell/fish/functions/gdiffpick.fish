function gdiffpick --description 'Seleciona um arquivo alterado e mostra o diff com Delta'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end
    if not git rev-parse --is-inside-work-tree >/dev/null 2>&1
        echo 'Este diretório não é um repositório Git.' >&2
        return 1
    end

    set -l files (git status --porcelain | string sub -s 4)
    if test (count $files) -eq 0
        echo 'Não há arquivos alterados.'
        return 0
    end

    set -l preview 'git diff --color=always -- {}'
    if type -q delta
        set preview 'git diff -- {} | delta'
    end
    set -l selected (printf '%s\n' $files | fzf --prompt='diff ❯ ' --header='Enter mostra o diff · Esc cancela' --preview "$preview")
    test -n "$selected"; or return 0
    git diff -- "$selected"
end
