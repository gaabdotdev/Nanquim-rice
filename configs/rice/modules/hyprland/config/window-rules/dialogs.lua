-- Diálogos e janelas transitórias.

-- Janelas modais ficam flutuantes e centralizadas.
hl.window_rule({
    name = "rice-modal-dialogs",
    match = { modal = true },
    float = true,
    center = true,
})

-- Diálogos comuns de arquivos e autenticação.
hl.window_rule({
    name = "rice-file-dialogs",
    match = {
        title = "^(Open File|Open Files|Save File|Save As|Open Folder|Abrir arquivo|Abrir arquivos|Salvar arquivo|Salvar como|Abrir pasta|Selecionar arquivo)$",
    },
    float = true,
    center = true,
})

hl.window_rule({
    name = "rice-authentication-dialogs",
    match = { class = "^(polkit-gnome-authentication-agent-1|hyprpolkitagent|org.kde.polkit-kde-authentication-agent-1)$" },
    float = true,
    center = true,
})
