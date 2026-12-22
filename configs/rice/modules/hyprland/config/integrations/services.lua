-- Integrações com serviços da sessão.
-- Importa o ambiente da sessão para o systemd do usuário e para o D-Bus,
-- permitindo que serviços ativados pelo D-Bus encontrem o Wayland.
hl.on("hyprland.start", function()
    hl.exec_cmd("systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XDG_SESSION_DESKTOP")
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XDG_SESSION_DESKTOP")
end)
