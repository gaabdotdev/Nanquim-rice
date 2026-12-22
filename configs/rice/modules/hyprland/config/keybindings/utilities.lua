-- Utilitários, captura de tela, bloqueio, recarga e saída.
local mainMod = "SUPER"
local rice = os.getenv("HOME") .. "/Documentos/gitHub/RICE/rice"

-- Captura de tela.
hl.bind("PRINT", hl.dsp.exec_cmd(rice .. " screenshots region"), { description = "Capturar região" })
hl.bind("SHIFT + PRINT", hl.dsp.exec_cmd(rice .. " screenshots full"), { description = "Capturar a tela" })
hl.bind("CTRL + PRINT", hl.dsp.exec_cmd(rice .. " screenshots clipboard"), { description = "Capturar região para a área de transferência" })
hl.bind("ALT + PRINT", hl.dsp.exec_cmd(rice .. " screenshots window"), { description = "Capturar a janela ativa" })

-- Bloquear a sessão.
hl.bind("CTRL + ALT + L", hl.dsp.exec_cmd(rice .. " lock"), { locked = true, description = "Bloquear sessão" })

-- Recarregar a configuração, preservando o atalho existente.
hl.bind(mainMod .. " + SHIFT + R", hl.dsp.exec_cmd("hyprctl reload"), { description = "Recarregar configuração" })

-- Saída protegida: SUPER + M abre um submapa de confirmação.
-- Return confirma a saída; Escape ou qualquer outra tecla cancela.
hl.define_submap("rice-exit", "reset", function()
    hl.bind("Return", hl.dsp.exit(), { description = "Confirmar saída do Hyprland" })
    hl.bind("Escape", hl.dsp.submap("reset"), { description = "Cancelar saída" })
    hl.bind("catchall", hl.dsp.submap("reset"))
end)
hl.bind(mainMod .. " + M", hl.dsp.submap("rice-exit"), { description = "Sair do Hyprland, com confirmação" })

-- Atalho de saída existente, preservado.
hl.bind(mainMod .. " + SHIFT + M", hl.dsp.exit())
