# Correções e problemas encontrados

## Problemas

| ID | Severidade | Problema | Causa | Situação |
|---|---|---|---|---|
| B1 | HIGH | O backup do Core não tinha snapshots e não incluía Kitty, shell e configurações do terminal. | `create_backup` considerava apenas o manifesto do Core e os destinos declarados; o terminal delega o deployment. | Corrigido |
| B2 | HIGH | A restauração não verificava integridade e não recusava backup incompleto. | Não havia `SHA256SUMS` nem estado de conclusão. | Corrigido |
| B3 | MEDIUM | A restauração por identificador mantinha arquivos criados depois do backup e recusava destino que fosse diretório. | Itens `absent` eram ignorados; diretório no destino gerava `IsADirectoryError`. | Corrigido para snapshots do ambiente |
| B4 | MEDIUM | O backup não registrava arquivos ignorados, relatório e erros de forma estruturada. | Manifesto limitado a rótulo, data e itens. | Corrigido |
| B5 | MEDIUM | O deployment não criava snapshot do ambiente antes de alterar configurações. | O backup do deployment cobria somente destinos substituídos que já existiam. | Corrigido |
| D1 | MEDIUM | Deployment interrompido podia deixar alterações fora do manifesto. | O manifesto era gravado somente depois de todos os itens. | Corrigido com registro `pending` antes de cada alteração e gravação incremental |
| D2 | MEDIUM | O inventário do Core omitia 80 entradas gerenciadas pelo terminal. | Os instaladores do terminal mantêm manifestos próprios. | Corrigido no inventário de `rice deployment verify` e `rice deployment status` |
| D3 | MEDIUM | A configuração ativa do Hyprland é externa ao repositório e conflita com o deployment. | O deployment do módulo Hyprland não foi aplicado; o arquivo existente pertence ao usuário. | Documentado; arquivo preservado |
| D4 | MEDIUM | `rice config validate` não validava a configuração ativa do Hyprland. | Validava somente `modules/hyprland/config/hyprland.lua`. | Corrigido |
| H1 | MEDIUM | `SUPER + SHIFT + S` tem funções diferentes na configuração ativa e no repositório. | Ativa: captura de área. Repositório: mover para `special:rice`. | Documentado; comportamento ativo preservado |
| H2 | LOW | A configuração ativa não possui navegação H/J/K/L, atalho de bloqueio e atalhos PRINT. | Esses atalhos estão na configuração do repositório, que não está implantada. | Documentado |
| S1 | HIGH | Notificações não funcionavam. | Nenhum daemon possuía `org.freedesktop.Notifications`; mako não estava instalado. | Corrigido com mako extraído em `~/.local/opt/mako-notifier` e ativação pelo D-Bus |
| B7 | LOW | Os snapshots iniciais incluíam `~/.config/zsh/zhistory`, o `HISTFILE` do zsh. | O nome `zhistory` não estava na lista de históricos excluídos. O arquivo tinha 0 bytes. | Corrigido para novos snapshots. A restauração de snapshots anteriores preserva o histórico atual |
| S2 | MEDIUM | Bloqueio e desbloqueio reais não foram testados. O hyprlock não está instalado e a configuração ativa não tem atalho de bloqueio. | O teste bloquearia a sessão em uso. O bloqueador disponível é o swaylock. | Pendente |
| S3 | LOW | Microfone indisponível no perfil de áudio ativo. | Perfil `output:analog-stereo`; lista de fontes vazia. | Documentado; perfil não alterado |
| S4 | LOW | Unidades com falha: `ydotool.service` e `me.proton.vpn.split_tunneling.service`. | Falhas externas aos serviços essenciais do RICE. | Documentado; unidades não alteradas |
| I1 | MEDIUM | O observador de eventos está parado e o socket não existe durante o uso normal. | `rice-events.service` não está instalado nem ativo. | Documentado; consumo testado com observador temporário |
| I2 | LOW | O estado do terminal em JSON contém saída textual. | `rice terminal status` encaminha a saída de `rice-terminal status`. | Documentado como pendência |
| I3 | LOW | Diretórios de schemas e contratos estão vazios. | Contratos definidos no código. | Documentado |
| I4 | LOW | `rice status` conta apenas arquivos do manifesto do Core. | Campo anterior à inclusão do inventário delegado. | Documentado; contagem consolidada disponível em `rice deployment status` |
| B6 | LOW | Alguns diretórios de backups anteriores têm modo 0775. | Permissões criadas pelos instaladores anteriores. | Documentado; backups preservados |
| P1 | INFO | `rice --version` leva em média 156 ms e `rice doctor`, 2,16 s. | Inicialização do Python, descoberta de módulos e diagnóstico completo. | Registrado na linha de base |

## Correções aplicadas

| Arquivo | Alteração | Motivo |
|---|---|---|
| `core/rice_core/backup/manager.py` | Snapshot do ambiente, formato 2, integridade, relatório, exclusões, verificação e restauração com backup de segurança. Exclusão de `zhistory` e preservação desse histórico ao restaurar backups anteriores | B1, B2, B3, B4, B7 |
| `core/rice_core/deployment/engine.py` | Snapshot antes do deployment, manifesto incremental com estado pendente, finalização dos backups de deployment e detecção de deployment interrompido | B5, D1 |
| `core/rice_core/deployment/inventory.py` | Inventário dos arquivos gerenciados pelo terminal e dos conflitos externos | D2, D3 |
| `core/rice_core/cli/commands/deployment.py` | Restauração com verificação, backup antes do instalador do terminal, inventário consolidado e validação da configuração ativa | B2, B5, D2, D4 |
| `core/rice_core/cli/main.py` | `rice backup --verify ID` | B2 |
| `core/rice_core/cli/parser.py` | Opção `--verify` de `rice backup` | B2 |
| `tests/unit/test_backup_recovery.py` | Testes de regressão de backup, restauração, corrupção, configuração inválida, deployment interrompido, inventário e histórico do zsh | Regressão |
| `modules/notifications/module.yaml` | Declara o deployment do arquivo de ativação do D-Bus | S1 |
| `modules/notifications/config/dbus-1/services/fr.emersion.mako.service` | Associa `org.freedesktop.Notifications` a `/home/gaab/.local/bin/mako` | S1 |
| `modules/notifications/README.md` | Documenta a instalação local do mako e a ativação pelo D-Bus | S1 |
| `tests/integration/clients/rice_client.py` | Clientes sem interface gráfica para JSON e eventos | Integração |
| `tests/integration/test_visual_clients.py` | Testes dos clientes, reconexão, timeout e ausência do socket | Integração |
| `docs/CONFIGURATION.md` | Nota sobre a configuração ativa externa do Hyprland e sobre o backup | Consistência documental |
| `docs/qa/pre-visual/` | Relatórios e evidências desta auditoria | Entrega |

## Testes de regressão

`python3 -m unittest discover -s tests -t .`

| Momento | Testes | Resultado |
|---|---:|---|
| Antes das alterações | 111 | OK |
| Depois das alterações | 123 | OK |

## Alterações fora do repositório

| Destino | Alteração |
|---|---|
| `~/.local/opt/mako-notifier/` | Conteúdo extraído do pacote `mako-notifier` 1.10.0-1 e cópia do pacote |
| `~/.local/bin/mako`, `~/.local/bin/makoctl` | Links para os executáveis extraídos |
| `~/.config/mako/config` | Link para `modules/notifications/config/mako/config` |
| `~/.local/share/dbus-1/services/fr.emersion.mako.service` | Link para `modules/notifications/config/dbus-1/services/fr.emersion.mako.service` |
| `~/.local/state/rice/deployment/manifest.json` | Registro das duas entradas do módulo de notificações |
| `~/.local/state/rice/backups/` | Snapshots criados durante a auditoria, todos preservados |

Backup anterior à instalação local do mako: `20261220-165301-905238-before-notification-fix-1fd23d`.
Backup anterior ao deployment das notificações: `20261220-165351-401070-before-install-446c5c`.

## Itens não alterados

- A configuração ativa do Hyprland.
- A configuração do Kitty e a aparência atual.
- Serviços do sistema e de usuário já existentes. O daemon de notificações do usuário foi acrescentado para corrigir S1.
- Pacotes instalados.
- Perfis de rede, firewall, SSH e credenciais.
- Backups anteriores.
- Histórico do Git.
