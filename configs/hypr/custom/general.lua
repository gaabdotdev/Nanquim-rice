-- Custom General Settings & Overrides (Lua)
--
-- API: hl.config({ section = { key = value } })

-- Teclado padrão: português do Brasil (ABNT2). Sem ru / Alt+Shift.
hl.config({
    input = {
        kb_layout  = "br",
        kb_variant = "abnt2",
        kb_options = "",
    },
    general = {
        -- A margem externa superior afastava as janelas da base dos menus
        -- do topo e deixava o wallpaper visível nessa faixa. As margens
        -- laterais e a inferior continuam com o valor do tema.
        gaps_out = { top = 0, right = 5, bottom = 5, left = 5 },
    },
})
