-- RICE — configuração operacional do Hyprland 0.55.2.
-- Esta versão do Hyprland carrega hyprland.lua quando o arquivo existe.
-- Cada responsabilidade fica em seu próprio arquivo.
--
-- Nenhuma opção de decoração, sombras, blur, bordas, gaps ou animações
-- é definida aqui.

-- Ambiente
require("environment.xdg")
require("environment.wayland")
require("environment.applications")
require("environment.session")

-- Monitores
require("monitors.detection")
require("monitors.profiles")

-- Entrada
require("input.keyboard")
require("input.mouse")
require("input.touchpad")

-- Áreas de trabalho
require("workspaces.definitions")
require("workspaces.rules")

-- Atalhos
require("keybindings.terminal")
require("keybindings.navigation")
require("keybindings.window-management")
require("keybindings.workspaces")
require("keybindings.media")
require("keybindings.hardware")
require("keybindings.utilities")
require("keybindings.reserved")

-- Regras funcionais de janelas
require("window-rules.functionality")
require("window-rules.dialogs")

-- Inicialização
require("autostart.services")
require("autostart.applications")

-- Programas e integrações
require("programs.defaults")
require("integrations.terminal")
require("integrations.services")

hl.config({
    misc = {
        -- Preserva o comportamento de VRR da configuração ativa.
        vrr = 1,
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
    },
})
