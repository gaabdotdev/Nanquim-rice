-- Aplicações iniciadas com a sessão.
hl.on("hyprland.start", function()
    -- Montagem de mídias removíveis, preservada da configuração ativa.
    -- O RICE não implementa montagem automática própria.
    hl.exec_cmd("udiskie --no-notify --no-tray")
end)
