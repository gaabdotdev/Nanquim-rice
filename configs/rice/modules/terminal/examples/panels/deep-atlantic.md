# Painéis preparados para integrações futuras

Os painéis existentes continuam independentes e só abrem quando chamados:

```bash
rice-terminal panel cava
rice-terminal panel btop
rice-terminal panel monitor
rice-terminal panel shell
rice-terminal panel stop all
```

Eles usam a configuração do Kitty carregada pelo usuário. Depois da aplicação do Deep Atlantic, o fundo, as cores e a fonte dos painéis seguem essa identidade.

O CAVA usa `~/.config/cava/config`, com o gradiente Deep Atlantic.
O Btop usa o tema `deep-atlantic`.

## Integração futura

Uma interface como a Dynamic Island pode chamar estes comandos:

```bash
rice-terminal panel cava --edge bottom --layer bottom
rice-terminal panel btop --edge right
rice-terminal panel monitor --edge top
rice-terminal panel shell --edge bottom
```

A Dynamic Island não faz parte desta implementação. Os comandos acima apenas deixam os painéis disponíveis para uma integração posterior.

`rice-terminal panel cava --dry-run` mostra o comando sem abrir o painel.
