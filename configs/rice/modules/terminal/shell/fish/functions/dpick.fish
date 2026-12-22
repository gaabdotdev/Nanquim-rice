function dpick --description 'Seleciona um contêiner Docker e mostra os detalhes, sem alterá-lo'
    if not type -q docker
        echo 'docker não está instalado.' >&2
        return 1
    end
    if not type -q fzf
        echo 'fzf não está instalado.' >&2
        return 1
    end
    set -l rows (docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}' 2>/dev/null)
    if test (count $rows) -eq 0
        echo 'Nenhum contêiner encontrado, ou o Docker não respondeu.' >&2
        return 1
    end
    set -l selected (printf '%s\n' $rows | fzf --prompt='contêiner ❯ ' --header='Enter mostra os detalhes · Esc cancela · nenhum contêiner é alterado' --preview 'set -l name (printf "%s" {} | cut -f1); docker inspect --format "Nome: {{.Name}}
Imagem: {{.Config.Image}}
Estado: {{.State.Status}}
Início: {{.State.StartedAt}}" "$name" 2>/dev/null')
    test -n "$selected"; or return 0
    set -l name (string split \t -- "$selected")[1]
    docker ps -a --filter "name=^$name\$" --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
end
