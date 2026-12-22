-- Exemplo de integração do terminal de acesso rápido com o Hyprland 0.55.2.
-- Este arquivo não é carregado automaticamente e não altera a configuração
-- ativa do Hyprland.
--
-- Para usar, copie o atalho desejado para a configuração do Hyprland,
-- por exemplo ~/.config/hypr/modules/keybinds.lua, e escolha uma combinação
-- que ainda não esteja em uso.
--
-- O comando rice-terminal precisa estar no PATH. O instalador cria
-- ~/.local/bin/rice-terminal.
--
-- No Kitty 0.41.1, rice-terminal quick-access usa uma instância única com
-- a classe rice-quick-access e move essa janela para a área de trabalho
-- especial special:rice-quick-access quando ela é ocultada.
-- A partir do Kitty 0.42.0, o mesmo comando chama
-- kitten quick-access-terminal.

-- Alternar a exibição do terminal de acesso rápido.
-- hl.bind("SUPER + grave", hl.dsp.exec_cmd("rice-terminal quick-access toggle"))

-- Exibir e ocultar separadamente.
-- hl.bind("SUPER + SHIFT + grave", hl.dsp.exec_cmd("rice-terminal quick-access show"))

-- Executar um programa em uma nova aba do terminal de acesso rápido.
-- hl.bind("SUPER + ALT + grave", hl.dsp.exec_cmd("rice-terminal quick-access run --tab -- btop"))

-- Painéis independentes, iniciados somente quando o atalho é usado.
-- hl.bind("SUPER + ALT + C", hl.dsp.exec_cmd("rice-terminal panel cava"))
-- hl.bind("SUPER + ALT + B", hl.dsp.exec_cmd("rice-terminal panel btop"))
