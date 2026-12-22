-- Integração com o módulo de terminal do RICE.
-- O terminal de acesso rápido usa a área especial special:rice-quick-access.
local terminal_cli = os.getenv("HOME") .. "/Documentos/gitHub/RICE/modules/terminal/bin/rice-terminal"

hl.bind("SUPER + grave", hl.dsp.exec_cmd(terminal_cli .. " quick-access toggle"), {
    description = "Alternar terminal de acesso rápido",
})

hl.window_rule({
    name = "rice-quick-access",
    match = { class = "^rice-quick-access$" },
    float = true,
    center = true,
})
