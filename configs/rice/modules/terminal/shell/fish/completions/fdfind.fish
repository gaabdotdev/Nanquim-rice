# O pacote fd-find do Debian instala o executável fdfind e a completion fd.fish.
# Esta completion permite completar também o nome fdfind.

if type -q fd
    complete -c fdfind --wraps fd
end
