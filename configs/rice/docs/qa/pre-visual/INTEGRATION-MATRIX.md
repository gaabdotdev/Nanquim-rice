# Matriz de integração entre os sete pilares

| Relação | Verificação | Resultado | Evidência |
|---|---|---|---|
| Backup + Deployment | O deployment com alterações cria e verifica um snapshot do ambiente antes de modificar destinos. O snapshot inclui os destinos declarados, os arquivos do terminal e as configurações ativas. | PASS | Instalação isolada do Hyprland registrou `environment_backup` `20261220-163915-971980-before-install-254b49`, com integridade verificada. O snapshot ativo contém 191 itens. |
| Deployment + Hyprland | Os imports da configuração ativa e da configuração do repositório apontam para arquivos existentes. As duas configurações passam em `Hyprland --verify-config`. | PASS com limitação | A configuração ativa é externa ao deployment e aparece como `CONFLICT`. Os arquivos modulares do repositório não estão implantados. |
| Hyprland + Services | A sessão Hyprland mantém o ambiente Wayland usado por portais, PipeWire e Polkit. O agente Polkit é iniciado por serviço de usuário. | PASS | Portais, PipeWire e `hyprpolkitagent` ativos. O mako é iniciado pelo D-Bus quando uma notificação é enviada, sem depender do autostart ativo do Hyprland. |
| Services + Performance | Os serviços necessários estão ativos sem duplicidade de agentes. | PASS | Um agente Polkit. PulseAudio inativo, com PipeWire fornecendo compatibilidade. Um processo do mako, com RSS de 18404 KiB. CPU ocupada média de 1,79% nas amostras anteriores à inclusão do mako. |
| Recovery + Deployment | O rollback restaura o conteúdo anterior ao deployment. O manifesto registra destinos pendentes durante a aplicação. | PASS | Rollback isolado recuperou hashes e modo. Entrada `pending` foi detectada e revertida. |
| Backup + Recovery | A restauração verifica a integridade antes de alterar destinos e salva o estado atual. | PASS | Backups corrompido e incompleto foram recusados sem alterar destinos. |
| Core + Visual Integration | Clientes sem interface consomem JSON e eventos sem acessar a lógica interna dos módulos. | PASS com limitação | Clientes passaram. O socket de eventos depende do observador em execução, que está parado por padrão. |
| Hyprland + Recovery | A validação detecta configuração ativa inválida e a restauração recupera uma configuração válida. | PASS | Import inexistente e erro de sintaxe produziram código 1 em `rice config validate`; a restauração voltou a `config ok`. |

## Contradições verificadas

| Ponto | Situação |
|---|---|
| Contagem de arquivos gerenciados | `rice status --json` informa 3 arquivos do manifesto do Core. `rice deployment status --json` informa 83 arquivos, incluindo o terminal. As duas contagens têm escopos diferentes. |
| Configuração do Hyprland | `docs/CONFIGURATION.md` descreve a configuração modular do repositório. A configuração ativa é outra e permanece externa. |
| Atalho `SUPER + SHIFT + S` | Ativo: captura de área. Repositório: mover janela para `special:rice`. A configuração ativa foi preservada. |
| Notificações | O schema define `notification.received`, e o adaptador monitora chamadas `Notify`. O mako recebe as notificações. A emissão desse evento não foi observada com o observador em execução. |
