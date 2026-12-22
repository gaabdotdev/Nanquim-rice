function proc --description 'Seleciona um processo e mostra os detalhes, sem encerrá-lo'
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end
    set -l selected (ps -eo pid,user,pcpu,pmem,comm --sort=-pcpu | fzf \
        --header='Enter mostra os detalhes · Esc cancela · nenhum processo é encerrado' \
        --header-lines=1 \
        --prompt='processo ❯ ' \
        --preview 'ps -p {1} -o pid,ppid,user,stat,etime,cmd')
    test -n "$selected"; or return 0
    set -l pid (string split -n ' ' -- (string trim -- "$selected"))[1]
    ps -p "$pid" -o pid,ppid,user,stat,etime,%cpu,%mem,cmd
end
