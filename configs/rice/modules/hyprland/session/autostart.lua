-- Processos essenciais iniciados com a sessão.
hl.on("hyprland.start", function()
    -- O agente gráfico de autenticação do polkit é iniciado pelo serviço
    -- de usuário hyprpolkitagent.service, habilitado para a sessão gráfica.

    -- Montagem automática de mídias removíveis.
    hl.exec_cmd("udiskie --no-notify --no-tray")

    -- API local do RICE Core, usada pelas integrações da RICE Island.
    hl.exec_cmd("systemctl --user start rice-daemon.socket")

    -- RICE Island, supervisionada pelo serviço de usuário rice-island.service.
    hl.exec_cmd("systemctl --user start rice-island.service")
end)
