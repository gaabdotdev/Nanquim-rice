-- Terminal.
local mainMod = "SUPER"

-- Abrir o Kitty.
hl.bind(mainMod .. " + Return", hl.dsp.exec_cmd("kitty"), { description = "Abrir Kitty" })

-- Abrir o gerenciador de arquivos já usado pelo usuário.
-- O RICE não fornece gerenciador de arquivos; este atalho existente é preservado.
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd("nautilus"), { description = "Abrir Nautilus" })
