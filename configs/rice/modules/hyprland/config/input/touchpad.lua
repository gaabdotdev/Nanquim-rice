-- Touchpad.
-- A auditoria não encontrou touchpad conectado. As opções e os gestos
-- existentes foram preservados para o caso de um touchpad ser conectado.
hl.config({
    input = {
        touchpad = {
            natural_scroll = true,
            scroll_factor = 1.0,
            disable_while_typing = true,
            tap_to_click = true,
            drag_lock = false,
            clickfinger_behavior = true,
        },
    },
})

hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 4, direction = "horizontal", action = "move" })
hl.gesture({ fingers = 3, direction = "down", action = "close" })
hl.gesture({ fingers = 3, direction = "up", action = "fullscreen" })
hl.gesture({ fingers = 4, direction = "down", action = "float" })
