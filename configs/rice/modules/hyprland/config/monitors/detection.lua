-- Detecção de monitores.
-- A regra genérica usa o modo preferido informado por cada saída,
-- posição automática e escala 1.0, como na configuração ativa.
-- Na auditoria, HDMI-A-1 estava em 1920x1080@74.973 Hz, escala 1.00.
hl.monitor({
    output = "",
    mode = "preferred",
    position = "auto",
    scale = 1.0,
})
