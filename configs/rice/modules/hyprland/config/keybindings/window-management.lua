-- Gerenciamento de janelas.
local mainMod = "SUPER"

hl.bind(mainMod .. " + Q", hl.dsp.window.close(), { description = "Fechar janela" })
hl.bind("ALT + F4", hl.dsp.window.close())

hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen(), { description = "Alternar tela cheia" })
hl.bind(mainMod .. " + SHIFT + F", hl.dsp.window.fullscreen())

hl.bind(mainMod .. " + V", hl.dsp.window.float({ action = "toggle" }), { description = "Alternar janela flutuante" })
hl.bind(mainMod .. " + W", hl.dsp.window.float({ action = "toggle" }))

-- Mover janelas.
hl.bind(mainMod .. " + SHIFT + H", hl.dsp.window.move({ direction = "l" }), { description = "Mover janela para a esquerda" })
hl.bind(mainMod .. " + SHIFT + J", hl.dsp.window.move({ direction = "d" }), { description = "Mover janela para baixo" })
hl.bind(mainMod .. " + SHIFT + K", hl.dsp.window.move({ direction = "u" }), { description = "Mover janela para cima" })
hl.bind(mainMod .. " + SHIFT + L", hl.dsp.window.move({ direction = "r" }), { description = "Mover janela para a direita" })

-- Redimensionar janelas.
hl.bind(mainMod .. " + ALT + H", hl.dsp.window.resize({ x = -40, y = 0, relative = true }), { repeating = true })
hl.bind(mainMod .. " + ALT + J", hl.dsp.window.resize({ x = 0, y = 40, relative = true }), { repeating = true })
hl.bind(mainMod .. " + ALT + K", hl.dsp.window.resize({ x = 0, y = -40, relative = true }), { repeating = true })
hl.bind(mainMod .. " + ALT + L", hl.dsp.window.resize({ x = 40, y = 0, relative = true }), { repeating = true })

-- Mover e redimensionar com o mouse.
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Alternar a divisão do layout dwindle.
hl.bind(mainMod .. " + ALT + T", hl.dsp.layout("togglesplit"), { description = "Alternar divisão do layout" })

-- Scratchpad.
hl.bind(mainMod .. " + S", hl.dsp.workspace.toggle_special("rice"), { description = "Alternar scratchpad" })
hl.bind(mainMod .. " + SHIFT + S", hl.dsp.window.move({ workspace = "special:rice" }), { description = "Mover janela para o scratchpad" })
