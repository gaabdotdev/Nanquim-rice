function cproj --description 'Seleciona um projeto com fzf e entra no diretório'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end

    set -l roots
    for dir in "$HOME/Documentos/gitHub" "$HOME/Documentos" "$HOME/Projects" "$HOME/projetos"
        test -d "$dir"; and set -a roots "$dir"
    end
    if type -q zoxide
        set -a roots (zoxide query --list 2>/dev/null)
    end

    set -l projects
    for root in $roots
        if test -d "$root/.git"
            set -a projects "$root"
        end
        if test -d "$root"
            for child in "$root"/*/
                set child (string trim -r -c / -- "$child")
                if test -d "$child/.git"
                    set -a projects "$child"
                end
            end
        end
    end

    set projects (printf '%s\n' $projects | awk 'NF && !seen[$0]++')
    if test (count $projects) -eq 0
        echo 'Nenhum projeto Git encontrado.' >&2
        return 1
    end

    set -l selected (printf '%s\n' $projects | fzf --prompt='projeto ❯ ' --header='Enter abre o diretório · Esc cancela' \
        --preview 'if command -v eza >/dev/null; eza --icons --group-directories-first -la {}; else; ls -la {}; end; echo; git -C {} status --short --branch 2>/dev/null | head -n 20')
    if test -z "$selected"
        commandline -f repaint
        return 0
    end
    cd -- "$selected"
end
