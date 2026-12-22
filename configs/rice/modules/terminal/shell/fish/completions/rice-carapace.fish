# Completions complementares do Carapace.
# O Carapace só é usado para comandos que não possuem arquivo de completion
# do Fish. As completions nativas não são removidas.
#
# A integração padrão `carapace _carapace fish` executa `complete -e` para
# muitos comandos e substitui completions existentes. Ela não é carregada.
#
# A função abaixo segue a chamada usada pela integração oficial do Carapace
# para o Fish, limitada aos comandos selecionados.

function __rice_carapace_complete --description 'Completion complementar do Carapace'
    set -l command $argv[1]
    set -l data
    set -l IFS ''
    set data (echo (commandline -cp)'' | sed "s/ \$/ ''/" | xargs carapace $command fish 2>/dev/null)
    if test $status -eq 1
        set data (echo (commandline -cp)"'" | sed "s/ \$/ ''/" | xargs carapace $command fish 2>/dev/null)
        if test $status -eq 1
            set data (echo (commandline -cp)'"' | sed "s/ \$/ ''/" | xargs carapace $command fish 2>/dev/null)
        end
    end
    printf '%s\n' $data
end

if type -q carapace
    set -l __rice_completion_dirs \
        "$HOME/.config/fish/completions" \
        /usr/share/fish/completions \
        /usr/share/fish/vendor_completions.d \
        "$HOME/.local/share/fish/vendor_completions.d" \
        "$HOME/.local/share/fish/generated_completions"

    for __rice_cmd in mise atuin hyperfine rice-terminal
        type -q $__rice_cmd; or continue
        set -l __rice_has_native 0
        for __rice_dir in $__rice_completion_dirs
            if test -e "$__rice_dir/$__rice_cmd.fish"
                set __rice_has_native 1
                break
            end
        end
        if test $__rice_has_native -eq 0
            complete -c $__rice_cmd -f -a "(__rice_carapace_complete $__rice_cmd)"
        end
    end
    set -e __rice_cmd
end
