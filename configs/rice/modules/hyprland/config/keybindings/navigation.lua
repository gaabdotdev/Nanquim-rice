-- Navegação entre janelas e monitores.
local mainMod = "SUPER"

hl.bind(mainMod .. " + H", hl.dsp.focus({ direction = "left" }), { description = "Foco à esquerda" })
hl.bind(mainMod .. " + J", hl.dsp.focus({ direction = "down" }), { description = "Foco abaixo" })
hl.bind(mainMod .. " + K", hl.dsp.focus({ direction = "up" }), { description = "Foco acima" })
hl.bind(mainMod .. " + L", hl.dsp.focus({ direction = "right" }), { description = "Foco à direita" })

-- Setas preservadas da configuração ativa.
hl.bind(mainMod .. " + left", hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + up", hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + down", hl.dsp.focus({ direction = "down" }))

-- Foco entre monitores.
hl.bind(mainMod .. " + CTRL + H", hl.dsp.focus({ monitor = "l" }), { description = "Foco no monitor à esquerda" })
hl.bind(mainMod .. " + CTRL + L", hl.dsp.focus({ monitor = "r" }), { description = "Foco no monitor à direita" })
hl.bind(mainMod .. " + CTRL + left", hl.dsp.focus({ monitor = "l" }))
hl.bind(mainMod .. " + CTRL + right", hl.dsp.focus({ monitor = "r" }))

-- Alternar para a janela seguinte ou anterior.
hl.bind("ALT + TAB", hl.dsp.window.cycle_next(), { description = "Próxima janela" })
hl.bind("ALT + SHIFT + TAB", hl.dsp.window.cycle_next({ next = false }), { description = "Janela anterior" })
