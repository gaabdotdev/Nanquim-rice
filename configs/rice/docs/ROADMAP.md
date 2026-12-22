# Roteiro

## Concluído nesta etapa

- Auditoria do sistema e do repositório.
- Core com CLI, manifestos, deployment, backup, logs e diagnóstico.
- Configuração modular do Hyprland no repositório.
- Integração do módulo de terminal existente.
- Módulos de serviços, rede, mídia, saúde, energia, segurança, área de transferência, capturas, dispositivos, notificações, contextos e aplicativos padrão.
- Sistema de eventos.
- Testes e documentação.

## Pendente antes do uso na sessão ativa

1. Revisar `./rice install --dry-run` e `./rice config diff`.
2. Decidir se `~/.config/hypr/hyprland.lua` deve ser substituído pelo link para o repositório, com backup.
3. Decidir se a configuração funcional do módulo de terminal deve ser instalada.
4. Recarregar o Hyprland depois da instalação e testar os atalhos fisicamente.
5. Decidir sobre a instalação de `mako-notifier` e `hyprlock`.
6. Decidir sobre as ferramentas opcionais `iperf3`, `librespeed-cli`, `wavemon` e `smartmontools`.
7. Habilitar `rice-events.service` se o registro contínuo de eventos for desejado.
8. Configurar o Client ID do Spotify se a integração com a Web API for desejada.
9. Definir a licença do repositório.

## Próxima etapa: experiência visual

A camada visual poderá consultar:

- `rice network status --json`
- `rice media status --json`
- `rice media artwork --json`
- `rice health --json`
- `rice power status --json`
- `rice workspace list --json`
- `rice notifications status --json`
- `rice context status --json`
- eventos em `$XDG_STATE_HOME/rice/events/events.jsonl` ou no socket `$XDG_RUNTIME_DIR/rice/events.sock`

Itens reservados para essa etapa: launcher em `SUPER + R`, paleta de comandos em `SUPER + SPACE` e interface de painéis em `SUPER + SHIFT + SPACE`.

Barra, launcher, wallpaper, Dynamic Island, widgets, temas e efeitos visuais não fazem parte desta etapa.
