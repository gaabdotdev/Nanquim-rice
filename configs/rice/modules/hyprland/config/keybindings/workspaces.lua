-- Áreas de trabalho nativas.
local mainMod = "SUPER"

for i = 1, 9 do
    hl.bind(mainMod .. " + " .. i, hl.dsp.focus({ workspace = i }), { description = "Ir para a área de trabalho " .. i })
    hl.bind(mainMod .. " + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }), { description = "Mover janela para a área de trabalho " .. i })
end

-- Área de trabalho anterior.
hl.bind(mainMod .. " + TAB", hl.dsp.focus({ workspace = "previous" }), { description = "Área de trabalho anterior" })

-- Navegação entre áreas existentes, em ordem.
hl.bind(mainMod .. " + SHIFT + TAB", hl.dsp.focus({ workspace = "e-1" }), { description = "Área de trabalho existente anterior" })
hl.bind(mainMod .. " + CTRL + TAB", hl.dsp.focus({ workspace = "e+1" }), { description = "Próxima área de trabalho existente" })

-- Mover a janela para outro monitor.
hl.bind(mainMod .. " + CTRL + SHIFT + H", hl.dsp.window.move({ monitor = "l" }))
hl.bind(mainMod .. " + CTRL + SHIFT + L", hl.dsp.window.move({ monitor = "r" }))
