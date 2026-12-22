# O pacote bat do Debian instala o executável batcat e a completion batcat.fish.
# O comando bat existe neste sistema por meio de ~/.local/bin/bat -> /usr/bin/batcat.
# Esta completion faz o comando bat reutilizar as opções de batcat.

if type -q batcat
    complete -c bat --wraps batcat
end
