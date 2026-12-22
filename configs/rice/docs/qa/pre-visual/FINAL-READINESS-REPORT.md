# Relatório final de readiness — RICE v0.1

## 1. Resumo executivo

A infraestrutura do RICE v0.1 possui backup com restauração comprovada em ambiente isolado, rollback de deployment comprovado e inventário rastreável dos arquivos gerenciados pelo Core e pelo terminal.

O Hyprland ativo é válido e funciona sem componentes visuais futuros. Áudio de saída, portais, Polkit e notificações estão funcionando.

No início da auditoria, as notificações falhavam porque nenhum daemon possuía `org.freedesktop.Notifications`. O mako foi extraído no diretório do usuário e passou a ser ativado pelo D-Bus. O envio de teste terminou com código 0, e a notificação apareceu na captura da tela.

A configuração ativa do Hyprland continua externa ao repositório. Ela foi preservada.

## 2. Matriz dos sete pilares

| Pilar | Prioridade | Resultado | Evidência | Pendências |
|---|---|---|---|---|
| Backup | P0 | PASS | [01-backup-audit.md](01-backup-audit.md) | Diretórios de backups antigos com modo 0775; snapshots iniciais contêm `zhistory`, que estava vazio |
| Deployment | P0 | PASS com limitações | [02-deployment-audit.md](02-deployment-audit.md) | Configuração ativa do Hyprland externa; destinos declarados não implantados |
| Hyprland | P0 | PASS com limitações | [03-hyprland-audit.md](03-hyprland-audit.md) | Atalhos ausentes na configuração ativa; conflito de `SUPER + SHIFT + S`; um monitor |
| Services | P0 | PASS com limitações | [04-services-audit.md](04-services-audit.md) | Bloqueio real não testado; microfone indisponível; testes interativos de portais e Polkit não executados |
| Performance | P1 | PASS | [05-performance-baseline.md](05-performance-baseline.md) | Medição inclui aplicações do usuário abertas |
| Recovery | P1 | PASS | [06-recovery-audit.md](06-recovery-audit.md) | Recuperação pelo TTY documentada, sem execução real |
| Visual Integration | P1 | PASS com limitações | [07-visual-integration-readiness.md](07-visual-integration-readiness.md) | Observador de eventos parado; estado do terminal em texto; schemas em arquivos ausentes |

## 3. Problemas encontrados

A lista completa está em [CORRECTIONS.md](CORRECTIONS.md).

| Severidade | Problemas |
|---|---|
| CRITICAL | Nenhum |
| HIGH | Backup do Core sem cobertura do ambiente e sem verificação de integridade, corrigidos. Notificações indisponíveis, corrigido. |
| MEDIUM | Restauração de arquivos criados depois do backup; ausência de snapshot antes do deployment; deployment interrompido fora do manifesto; inventário sem o terminal; validação sem a configuração ativa; configuração ativa externa do Hyprland; conflito de atalho; bloqueio real não testado; observador de eventos parado. |
| LOW | Atalhos ausentes na configuração ativa; microfone; unidades com falha; estado textual do terminal; schemas vazios; contagem de `rice status`; permissões de backups antigos; histórico vazio do zsh nos snapshots iniciais, corrigido para novos snapshots. |

## 4. Correções aplicadas

- `rice backup` cria snapshot do ambiente com identificação, manifesto, hashes, arquivos incluídos, arquivos ignorados, erros e relatório.
- A restauração verifica a integridade e recusa backups corrompidos ou incompletos.
- A restauração de snapshots recupera links, permissões e diretórios, e preserva em backup de segurança os arquivos acrescentados depois.
- O deployment cria snapshot do ambiente antes de alterar destinos.
- O manifesto de deployment registra cada destino como pendente antes da alteração.
- O inventário do deployment inclui os arquivos gerenciados pelo terminal.
- `rice config validate` verifica a configuração ativa do Hyprland.
- Foram adicionados testes de regressão e clientes de integração sem interface gráfica.
- O histórico `~/.config/zsh/zhistory` passou a ser excluído dos novos snapshots.
- O mako 1.10.0-1 foi extraído em `~/.local/opt/mako-notifier`. A configuração funcional e o arquivo de ativação do D-Bus foram implantados a partir do repositório.

Arquivos modificados: listados em [CORRECTIONS.md](CORRECTIONS.md).

## 5. Resultados dos testes

| Teste | Resultado |
|---|---|
| Suíte automatizada | PASS: 123 testes |
| Criação e verificação do snapshot ativo | PASS |
| Restauração isolada de conteúdo, permissões e links | PASS |
| Exclusão de cookie e chave privada do backup | PASS |
| Recusa de backup corrompido | PASS |
| Recusa de backup incompleto | PASS |
| `rice config validate` | PASS |
| `rice config deploy --dry-run` | PASS; conflito do Hyprland informado; nenhum arquivo alterado |
| `rice config diff` | PASS |
| Integridade dos arquivos gerenciados | PASS: 83 entradas OK |
| Conflito da configuração ativa do Hyprland | FAIL esperado na verificação: `rice deployment verify` código 5 por conflito externo |
| Validação da configuração ativa e da configuração do repositório do Hyprland | PASS |
| Workspaces 1 a 9 | PASS |
| Janelas temporárias: foco, floating, fullscreen, movimentação, redimensionamento e fechamento | PASS |
| Monitor conectado | PASS |
| Múltiplos monitores | NOT_AVAILABLE |
| Reconexão de monitor | NOT_TESTED |
| PipeWire e WirePlumber | PASS |
| Reprodução de áudio | Comando com código 0; saída pelo monitor NOT_TESTED, gravação silenciosa |
| Microfone | NOT_AVAILABLE |
| Portais: serviços e interfaces | PASS |
| Portais: compartilhamento, captura pelo portal e seletor de arquivos | NOT_TESTED |
| Polkit: agente único ativo | PASS |
| Polkit: autenticação gráfica | NOT_TESTED |
| Notificação de teste no início | FAIL |
| Notificação de teste após a correção | PASS; código 0 e exibição confirmada na captura |
| Urgências baixa, normal e crítica | PASS |
| Modo não perturbe | PASS; notificação registrada e ausente da captura |
| Reativação do mako pelo D-Bus | PASS |
| Bloqueio em modo dry-run | PASS |
| Bloqueio e desbloqueio reais | NOT_TESTED |
| Suspensão | NOT_TESTED; suspensão mascarada |
| Rollback isolado do deployment | PASS |
| Arquivo removido, modificado, link quebrado, import inexistente e configuração inválida | PASS |
| Deployment interrompido | PASS |
| Clientes JSON | PASS |
| Consumo do socket de eventos com observador temporário | PASS |
| Socket sem observador | NOT_AVAILABLE |
| Eventos definidos no schema e não observados | NOT_TESTED |
| Desenvolvimento de componentes visuais | NOT_APPLICABLE |

## 6. Performance

| Métrica | Valor |
|---|---:|
| CPU ocupada, média de 10 amostras | 1,79% |
| Memória usada, média de 5 amostras | 10351 MiB de 31988 MiB |
| Swap usada | 0 MiB |
| Processos | 423 |
| Boot | 1 min 15,169 s |
| Gerenciador systemd do usuário | 1,515 s |
| Janela do Kitty até aparecer | 421,42 ms |
| Fish interativo | 45,50 ms |
| Starship prompt | 1,85 ms |
| `rice --version` | 156,01 ms |
| `rice doctor` | 2155,76 ms |
| Autocomplete do Fish para `rice` | 24,08 ms |

## 7. Recuperação

O snapshot inicial `20261220-164432-178350-pre-visual-baseline-27c9ba` contém 191 itens, está completo e passou na verificação de integridade.

O snapshot final `20261220-165424-554589-pre-visual-final-3cc0a4` contém 191 itens, inclui a configuração e a ativação do mako, exclui `~/.config/zsh/zhistory` e passou na verificação de integridade.

A restauração isolada recuperou o estado original, incluindo hashes, permissões, propriedade e links simbólicos.

O rollback isolado do deployment do Hyprland recuperou o hash `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` e o modo `0640`.

O procedimento por TTY está em [06-recovery-audit.md](06-recovery-audit.md).

## 8. Integração

Os clientes de teste consumiram estado do sistema, rede, latência, mídia, workspaces, monitores, janelas, serviços, módulos, áudio, terminal e eventos.

O socket Unix entregou `workspace.changed` e `window.focus.changed` durante a execução temporária do observador. O socket tem modo `0600`.

Não há servidor TCP.

## 9. Pendências

1. Testar bloqueio e desbloqueio reais em momento autorizado. O bloqueador disponível é o swaylock; o hyprlock não está instalado.
2. O mako foi instalado somente no diretório do usuário. O banco de pacotes do Debian continua sem o pacote `mako-notifier`. O arquivo de ativação usa o caminho `/home/gaab/.local/bin/mako`. O início do daemon após um novo login não foi observado por reinício da sessão; a reativação pelo D-Bus foi observada na sessão atual.
3. Decidir se a configuração do Hyprland do repositório deve substituir a configuração ativa. A substituição mudaria `SUPER + SHIFT + S`.
4. Decidir se o observador de eventos deve permanecer ativo para interfaces futuras.
5. Estruturar o estado do terminal em JSON, se a camada visual precisar desses campos.
6. Testar compartilhamento de tela, seletor de arquivos e autenticação gráfica do Polkit de forma interativa.
7. Confirmar a saída de áudio por captura do monitor.
8. Revisar as permissões 0775 de diretórios de backups antigos, sem apagar backups.

## 10. Decisão de readiness

`READY WITH DOCUMENTED LIMITATIONS`

Backup, restauração, rastreabilidade do deployment gerenciado, notificações, rollback e contratos de integração foram comprovados. Permanecem limitações documentadas: a configuração ativa do Hyprland é externa ao repositório, o bloqueio real e alguns testes interativos não foram executados, e o observador de eventos não permanece ativo por padrão. Essas limitações precisam ser consideradas antes de depender dessas funções na camada visual.
