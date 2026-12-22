-- Regras funcionais de janelas.
-- Nenhuma regra altera decoração, bordas, sombras, opacidade ou animações.

-- Corrige problemas de arrastar em janelas XWayland sem classe nem título.
-- Regra presente no exemplo oficial do Hyprland 0.55.2.
hl.window_rule({
    name = "rice-fix-xwayland-drags",
    match = {
        class = "^$",
        title = "^$",
        xwayland = true,
        float = true,
        fullscreen = false,
        pin = false,
    },
    no_focus = true,
})

-- Janelas picture-in-picture ficam flutuantes e visíveis sobre as demais.
hl.window_rule({
    name = "rice-picture-in-picture",
    match = { title = "^(Picture-in-Picture|Picture in picture|Imagem na imagem)$" },
    float = true,
    pin = true,
})
