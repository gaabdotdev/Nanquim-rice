# Evidências

Data: 2026-12-20. Diretório: `/home/gaab/Documentos/gitHub/RICE`.

## Estado inicial

| Item | Evidência |
|---|---|
| Branch | `main` |
| HEAD | `0b98da3` “Changes” |
| Commit anterior | `c36de78` “Firt commit” |
| Alterações não commitadas no início | Nenhuma |
| `rice backup --list` | `0 backup(s).` |
| `rice deployment verify` | Somente `OK core /home/gaab/.local/bin/rice` |
| Testes | 111 testes, OK, 33,246 s |
| Wiki | A busca por RICE retornou `status=no_hits`, com recuperação degradada. O histórico foi lido em `karpathyWiki/GaabOS/log.md`. |

## Arquivos de evidência

| Arquivo | Conteúdo |
|---|---|
| [evidence/environment-backup-manifest.json](evidence/environment-backup-manifest.json) | Manifesto do snapshot ativo `20261220-164432-178350-pre-visual-baseline-27c9ba` |
| [evidence/final-environment-backup-manifest.json](evidence/final-environment-backup-manifest.json) | Manifesto do snapshot final `20261220-165424-554589-pre-visual-final-3cc0a4` |
| [evidence/final-environment-backup-report.json](evidence/final-environment-backup-report.json) | Relatório do snapshot final |
| [evidence/notifications-status.json](evidence/notifications-status.json) | Estado das notificações depois da correção |
| [evidence/environment-backup-report.json](evidence/environment-backup-report.json) | Relatório desse snapshot |
| [evidence/deployment-status.json](evidence/deployment-status.json) | Inventário consolidado do deployment |
| [evidence/deployment-verify.json](evidence/deployment-verify.json) | Verificação de integridade do deployment |
| [evidence/doctor.json](evidence/doctor.json) | Diagnóstico final: OK 72, WARNING 11, NOT_AVAILABLE 14, NOT_TESTED 2 |
| [evidence/unittest.txt](evidence/unittest.txt) | 123 testes, OK |
| [evidence/deployment-status.json](evidence/deployment-status.json) e [evidence/deployment-verify.json](evidence/deployment-verify.json) | Atualizados ao final, com 83 entradas gerenciadas |
| [evidence/performance-startup.json](evidence/performance-startup.json) | Medições do Hyperfine |
| [evidence/performance-startup.md](evidence/performance-startup.md) | Tabela do Hyperfine |
| [evidence/kitty-window-startup.json](evidence/kitty-window-startup.json) | Tempo até a janela do Kitty aparecer |
| [evidence/idle-cpu.txt](evidence/idle-cpu.txt) | Amostras de CPU |
| [evidence/integration-clients.json](evidence/integration-clients.json) | Resultado dos clientes de integração |
| [evidence/live-event-socket-client.json](evidence/live-event-socket-client.json) | Consumo do socket de eventos durante o observador temporário |
| [evidence/events-watch.json](evidence/events-watch.json) | Resumo do observador temporário |

## Restauração isolada

| Evidência | Valor |
|---|---|
| Diretório | `/tmp/rice-backup-isolated-iDH7/home` |
| Backup | `20261220-163854-448320-isolated-dc6143` |
| Restauração | Código 0 |
| Estado restaurado igual ao original | Sim: tipo, hash, modo, UID, GID e destino dos links |
| Backup corrompido | Restauração recusada, código 1 |
| Backup incompleto | Restauração recusada, código 1 |

## Rollback isolado

| Evidência | Valor |
|---|---|
| Diretório | `/tmp/rice-recovery-isolated-AKCb/home` |
| Hash original de `hyprland.lua` | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |
| Hash após rollback do deployment | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |
| Hash após restauração de configuração inválida | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |
| Hash após restauração de link quebrado | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |
| Hash após rollback de deployment interrompido | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |

## Configuração ativa preservada

| Arquivo | SHA-256 ao final |
|---|---|
| `~/.config/hypr/hyprland.lua` | `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385` |
| `~/.config/hypr/modules/keybinds.lua` | `655f4ba3ecd24080022793055e178435ce37b5f18cfc0dbe4efd2bbeff8bd781` |
| `~/.config/kitty/kitty.conf` | `73c651704b047c54d03594eafc596352f59429fa93b5b16fce8eab4c67f4712d` |
| `~/.config/kitty/theme.conf` | `59afb485f3f7ba20493d4236d872d053e0a4423b70c896a35956bae811ade3c9` |

## Serviços

Estado inicial:

```text
notify-send --app-name="RICE audit" "RICE pre-visual audit" "Teste de notificação da auditoria pré-visual"
GDBus.Error:org.freedesktop.DBus.Error.ServiceUnknown: The name org.freedesktop.Notifications was not provided by any .service files
```

Código de saída: 1.

Depois da instalação local do mako:

| Verificação | Resultado |
|---|---|
| `notify-send` | Código 0 |
| Proprietário de `org.freedesktop.Notifications` | `mako`, comando `/home/gaab/.local/bin/mako` |
| Captura com notificação normal | Notificação visível no canto superior direito |
| Captura com modo não perturbe | Notificação ausente da tela e presente em `makoctl list` |
| Reativação após encerrar o mako | Novo `notify-send` com código 0 iniciou outro processo do mako |
| Pacote baixado | SHA-256 `690ce199779e61252d59c7d62d8f27344e23f7eda67c0106ff7acaafae90e9b2` |

As capturas de tela não foram copiadas para o repositório porque mostram o conteúdo do navegador aberto na sessão.

## Sessão ao final

| Item | Estado |
|---|---|
| Workspace ativo | 1 |
| Janelas | Kitty no workspace 2 e Brave no workspace 1 |
| Janelas temporárias de teste | Nenhuma |
| Observador de eventos | Parado |
| `rice-events.service` | Inativo |
| Daemon de notificações | Um processo `mako` |
| Modo não perturbe | Desativado |
| Agente Polkit | Um processo `hyprpolkitagent` |
