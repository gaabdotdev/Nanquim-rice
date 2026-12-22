-- Serviços da sessão.
-- O agente do polkit é iniciado pelo serviço de usuário
-- hyprpolkitagent.service. Ele não é iniciado aqui, para evitar dois agentes.
--
-- Os portais XDG são ativados pelo D-Bus.
-- hypridle pode ser iniciado pelo serviço de usuário quando o usuário
-- habilitar rice-hypridle.service. A inicialização automática não é feita
-- aqui porque este computador mantém a suspensão bloqueada para o homelab.
hl.on("hyprland.start", function()
    -- Inicia o daemon de notificações somente se estiver instalado
    -- e se nenhum daemon de notificações estiver registrado no D-Bus.
    hl.exec_cmd(os.getenv("HOME") .. "/Documentos/gitHub/RICE/modules/notifications/scripts/start-daemon.sh")
end)
