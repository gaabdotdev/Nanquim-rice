function sshpick --description 'Seleciona um host SSH e insere o comando na linha para revisão'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end

    set -l hosts
    set -l files "$HOME/.ssh/config"
    if test -d "$HOME/.ssh/config.d"
        set -a files "$HOME/.ssh/config.d"/*
    end
    set -l __rice_config "$HOME/.config"
    if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"
        set __rice_config "$XDG_CONFIG_HOME"
    end
    set -l managed "$__rice_config/rice-terminal/ssh/hosts"
    test -r "$managed"; and set -a files "$managed"

    for file in $files
        test -r "$file"; or continue
        while read -l key rest
            if test (string lower -- "$key") = host
                for host in (string split ' ' -- $rest)
                    if test -n "$host"; and not string match -q '*[*?!]*' -- "$host"
                        set -a hosts "$host"
                    end
                end
            end
        end < "$file"
    end

    if test -r "$HOME/.ssh/known_hosts"
        while read -l line
            set -l first (string split ' ' -- $line)[1]
            string match -q '|*|*' -- "$first"; and continue
            for host in (string split ',' -- $first)
                set host (string replace -r '^\[|\]:\d+$' '' -- $host)
                test -n "$host"; and set -a hosts "$host"
            end
        end < "$HOME/.ssh/known_hosts"
    end

    set hosts (printf '%s\n' $hosts | awk 'NF && !seen[$0]++' | sort)
    if test (count $hosts) -eq 0
        echo 'Nenhum host encontrado em ~/.ssh/config ou ~/.ssh/known_hosts.' >&2
        echo 'Exemplos de hosts do homelab: ~/.config/rice-terminal/ssh/hosts' >&2
        return 1
    end

    set -l selected (printf '%s\n' $hosts | fzf --prompt='ssh ❯ ' --header='Enter insere "kitten ssh HOST" na linha · Esc cancela' \
        --preview 'ssh -G {} 2>/dev/null | awk "/^(hostname|user|port|identityfile|proxyjump) /"')
    if test -z "$selected"
        commandline -f repaint
        return 0
    end

    set -l command "kitten ssh "(string escape -- "$selected")
    if not type -q kitten
        set command "ssh "(string escape -- "$selected")
    end
    set -l current (commandline)
    if test -n "$current"
        commandline -i " $command"
    else
        commandline -r -- "$command"
    end
    commandline -f repaint
end
