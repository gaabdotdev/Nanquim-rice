-- Preferência por Wayland nas aplicações que aceitam os dois protocolos.
-- O sufixo xcb mantém compatibilidade com aplicações sem suporte a Wayland.
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("MOZ_ENABLE_WAYLAND", "1")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
hl.env("GDK_BACKEND", "wayland,x11")
hl.env("SDL_VIDEODRIVER", "wayland,x11")
hl.env("_JAVA_AWT_WM_NONREPARENTING", "1")
