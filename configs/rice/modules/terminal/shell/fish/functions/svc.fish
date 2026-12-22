function svc --description 'Seleciona um serviço systemd e mostra o estado, sem alterá-lo'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end

    set -l scope system
    if test (count $argv) -gt 0; and test "$argv[1]" = --user
        set scope user
    end

    set -l units
    if test "$scope" = user
        set units (systemctl --user list-units --type=service --all --no-legend --no-pager --plain 2>/dev/null)
    else
        set units (systemctl list-units --type=service --all --no-legend --no-pager --plain 2>/dev/null)
    end
    if test (count $units) -eq 0
        echo 'Nenhum serviço encontrado.' >&2
        return 1
    end

    set -l preview 'systemctl status --no-pager --lines=12 {1}'
    if test "$scope" = user
        set preview 'systemctl --user status --no-pager --lines=12 {1}'
    end

    set -l selected (printf '%s\n' $units | fzf --prompt='serviço ❯ ' --header='Enter mostra o estado · Esc cancela · nenhum serviço é alterado' --preview "$preview")
    if test -z "$selected"
        return 0
    end
    set -l unit (string split ' ' -- (string trim -- "$selected"))[1]
    if test "$scope" = user
        systemctl --user status --no-pager --lines=20 -- "$unit"
    else
        systemctl status --no-pager --lines=20 -- "$unit"
    end
end
