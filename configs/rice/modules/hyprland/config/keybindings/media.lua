-- Controle de mídia por MPRIS, usando playerctl.
hl.bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { locked = true })
hl.bind("XF86AudioStop", hl.dsp.exec_cmd("playerctl stop"), { locked = true })

-- Alternativas pelo teclado, para teclados sem teclas multimídia.
hl.bind("SUPER + ALT + P", hl.dsp.exec_cmd("playerctl play-pause"), { description = "Reproduzir ou pausar" })
hl.bind("SUPER + ALT + N", hl.dsp.exec_cmd("playerctl next"), { description = "Próxima faixa" })
hl.bind("SUPER + ALT + B", hl.dsp.exec_cmd("playerctl previous"), { description = "Faixa anterior" })
