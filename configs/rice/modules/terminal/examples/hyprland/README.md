# Exemplo de integração com o Hyprland

`quick-access.lua` mostra atalhos para o terminal de acesso rápido e para os painéis, na sintaxe Lua usada pelo Hyprland 0.55.2.

O arquivo contém apenas comentários. Ele não é instalado e não modifica `~/.config/hypr/`.

Antes de ativar um atalho, confira se a combinação já está ocupada. Na configuração observada, `SUPER + Return` abre o Kitty e `SUPER + E` abre o Nautilus.

O terminal de acesso rápido usa a classe de janela `rice-quick-access`. Quando oculto, ele fica na área de trabalho especial `special:rice-quick-access`. As áreas de trabalho numeradas do Hyprland não são alteradas.
