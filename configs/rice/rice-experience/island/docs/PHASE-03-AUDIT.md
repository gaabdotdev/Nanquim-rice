# Auditoria inicial — RICE Island, Fase 03

Data: 2026-12-21. Repositório: `/home/gaab/Documentos/gitHub/RICE`. Branch `customization`, HEAD `51d49a8`.

Esta auditoria foi feita antes das alterações de código da Fase 03. Ela distingue o que está implementado do que ainda não foi documentado ou validado.

## 1. Estado do repositório

| Item | Observado |
|---|---|
| Versão da ilha | `0.2.0` em `rice-experience/island/VERSION` e em `shell.qml` |
| Versão do RICE Core | `0.2.0` |
| Alterações não commitadas | `M core/rice_core/cli/platform_commands.py`, `?? rice-experience/` |
| Arquivo inesperado | `rice-experience/island/?`, 34 bytes, conteúdo `{"command":"pause","request":"p"}` |
| Processo da ilha | Quickshell PID 85037, versão 0.2.0, estado `IDLE` |
| Adaptador | `bridge.py`, PID 85050 |
| Ambiente do processo | `RICE_ISLAND_OUTSIDE_CLICK=0`, portanto o clique externo não fecha esta instância |
| Daemon | `rice-daemon`, PID 27498 |

A consulta `evolve status`, executada durante esta auditoria para verificar se havia uma interface do EvolveLoop, criou o diretório não rastreado `.evolveloop/` na raiz do repositório, com `state.db` de 225280 bytes às 09:09. O diretório foi mantido.

Backup anterior às alterações da Fase 03: `/home/gaab/.rice-backups/rice-island-phase03-before-20261221-090930/`.

## 2. Fase 01

A base permanece em `rice-experience/island/`:

- uma única `PanelWindow`, camada overlay, namespace `rice-island`;
- estados `IDLE` 30 × 30, `COMPACT` 540 × 30 e `EXPANDED` com largura `min(600, largura da tela − 30)`;
- margem superior 15 e margem inferior de segurança 15;
- máquina de estados, geometria e transições interrompíveis;
- durações 220, 200, 290, 250, 350 e 320 ms;
- paleta monocromática e fonte Inter;
- clique, rolagem, Escape e clique externo;
- Mock Mode.

As interações reais de ponteiro e teclado da Fase 01 continuam registradas como `NOT_TESTED` no relatório daquela fase.

## 3. Fase 02

Implementado no código:

| Área | Arquivos |
|---|---|
| Política de eventos | `core/policies/EventPolicy.js` |
| Coordenador | `core/events/EventCoordinator.js`, `core/events/IslandEventController.qml` |
| Apresentação de mídia | `core/presentation/MediaModel.js`, `core/presentation/PresentationModel.qml` |
| Adaptador | `integrations/platform/bridge.py`, `PlatformBridge.qml`, `player_selection.py` |
| Mídia compacta | `components/compact/MediaCompact.qml` |
| Player expandido | `components/expanded/media/` |
| Capa compartilhada | `components/shared/AlbumArtwork.qml`, posicionada por `components/IslandSurface.qml` |
| Volume e notificações compactos | `components/compact/VolumeCompact.qml`, `NotificationCompact.qml` |

Resultados gravados:

| Arquivo | Resultado |
|---|---|
| `tests/integration/last-phase02-results.json` | 30 PASS |
| `tests/integration/last-platform-results.json` | 40 PASS |
| `tests/integration/last-runtime-results.json` | 54 PASS |

Pendências de encerramento da Fase 02:

- `docs/` contém `PHASE-02-AUDIT.md`, mas não contém os relatórios de arquitetura, políticas, integrações, desempenho, testes, rollback e implementação pedidos para a Fase 02.
- As capturas da Fase 02 estão em `/tmp/rice-island-phase02/evidence/` e não foram copiadas para `docs/evidence/`.
- O log da wiki termina no registro da Fase 01.
- `scripts/validate.sh` não executa os testes novos da Fase 02.
- A apresentação definitiva das letras e o indicador de reprodução no estado compacto continuam pendentes de aprovação, conforme a auditoria da Fase 02.
- A instância em execução mantém o clique externo desativado.

O teste da Fase 02 verifica que uma expansão sem contexto de mídia conserva `expandedContext == "overview"`. A Fase 03 pode substituir o conteúdo demonstrativo pela tab Início, mantendo esse identificador de contexto para a visão geral.

## 4. Conteúdo expandido atual

`components/expanded/ExpandedContent.qml` mostra o `MediaPanel` quando o contexto é mídia. Nos demais casos mostra o cabeçalho “RICE Island”, o texto “Prévia demonstrativa · dados simulados” e quatro cartões demonstrativos: Connectivity, Media, System e Activity.

Não há tabs.

`IslandWindow.qml` escolhe o contexto expandido assim:

- conteúdo alto de desenvolvimento: visão geral;
- contexto solicitado `media`: mídia;
- contexto solicitado `overview`: visão geral;
- evento ativo de mídia: mídia;
- demais casos: visão geral.

O clique na ilha em `IDLE` ou `COMPACT` solicita a expansão. Não existe seleção contextual para volume, notificação ou conectividade.

## 5. Eventos atuais

O coordenador da Fase 02 possui normalização, duplicidade por identificador, rejeição de eventos antigos, coalescência por grupo, fila ordenada por prioridade, limite de 16 itens, histórico de 30, expiração e supressão de notificações.

Prioridades atuais, em que o valor maior vence:

| Classe da Fase 02 | Valor |
|---|---:|
| critical | 60 |
| volume | 50 |
| notificationImportant | 40 |
| notificationNormal | 30 |
| media | 20 |
| informational | 10 |

Um evento novo substitui o ativo quando sua prioridade é maior ou igual. Os testes da Fase 02 exigem que o volume interrompa a apresentação da música e da notificação.

Lacunas em relação à Fase 03:

- não existem as classes P0, P1, P2 e P3;
- o modelo não registra contexto de apresentação, chave explícita de deduplicação, ações disponíveis nem capacidades necessárias;
- não há agrupamento de notificações semelhantes além da atualização pelo mesmo identificador;
- não há política contra starvation;
- o descarte por limite remove o último item da fila ordenada e registra o estado `discarded`;
- eventos de rede, bateria e energia definidos pelo Core não são reconhecidos pela política da ilha;
- o histórico do coordenador remove o conteúdo das notificações.

O contrato do Core em `core/rice_core/events/schema.py` inclui `network.connected`, `network.disconnected`, `network.signal.changed`, `network.state.changed`, `battery.low`, `battery.charging`, `battery.changed`, `power.profile.changed`, `device.connected`, `device.disconnected` e `system.service.failed`.

## 6. Providers disponíveis

As consultas abaixo passam pela API local do Core, exceto o brilho.

| Recurso | Interface existente | Estado observado |
|---|---|---|
| Rede geral | `network.status` | conectado, conectividade `full`; Ethernet `enp8s0` conectada |
| Ethernet | `network.ethernet.status`, `network.ethernet.interfaces` | `enp8s0`, conexão “Wired connection 1”, 1000 Mb/s, DHCP |
| Wi-Fi | `network.wifi.status`, `network.wifi.scan`, `network.wifi.profiles`, conexão e desconexão | hardware ausente; a consulta informa “Nenhuma interface Wi-Fi foi encontrada neste computador.” Existe um perfil salvo, “DigiplanNet-Aldair” |
| Bluetooth | `devices.bluetooth.status`, `devices.bluetooth.devices`, conexão e desconexão | serviço ativo, nenhum adaptador; “Nenhum adaptador Bluetooth foi encontrado.” |
| Áudio | `audio.status`, `audio.volume`, `audio.mute`, `audio.set-default` | saída padrão analógica, volume 45%, sem mute; entrada `Ryzen HD Audio Controller Estéreo`; `audio.mute` e `audio.volume` aceitam `--source` |
| Energia | `power.status`, `power.battery`, `power.profiles`, `power.set` | perfil ativo `performance`; perfis disponíveis `performance`, `balanced` e `power-saver`; `battery_present: false` |
| Brilho | `ddcutil` | monitor LG FULL HD em `card0-HDMI-A-1`, barramento `/dev/i2c-5`; leitura de VCP 0x10 retornou valor atual 1 e máximo 100. `/sys/class/backlight` está vazio. O usuário tem ACL de leitura e escrita em `/dev/i2c-5` |
| Notificações | `notifications.status`, `notifications.history`; observação D-Bus do adaptador | mako registrado, PID 19270; histórico com 8 linhas |
| Jobs | `jobs.list` pela API | 0 jobs. Tipos registrados incluem `network.benchmark`, `network.diagnose`, `diagnostics.doctor`, `backup.create` e `backup.verify` |
| Benchmarks | arquivos em `~/.local/state/rice/terminal/benchmarks/` e `network.history` | resultados anteriores do terminal existem; histórico de rede vazio |
| Downloads | nenhum provider identificado | indisponível |
| EvolveLoop | comando `evolve status` | respondeu que não havia Task/Plan validada no workspace. A integração é opcional pela especificação |

`bluetoothctl show` ficou sem resposta por mais de um minuto durante a auditoria e foi encerrado. O módulo de dispositivos já evita chamar `bluetoothctl` quando o serviço está inativo. A consulta pela API do Core respondeu dentro do limite.

Operações do Core que exigem confirmação incluem `network.wifi.disable`, `network.wifi.disconnect`, `devices.bluetooth.pair`, `devices.bluetooth.power`, `devices.bluetooth.remove` e `power.set`. A política de capacidades recusa essas operações sem `confirmed: true`.

A senha de Wi-Fi é solicitada pelo `nmcli --ask` em terminal interativo e não é aceita como argumento, segundo `modules/network/README.md`.

## 7. Confiabilidade observada

Há 29 processos `pactl subscribe`. Um pertence ao adaptador atual, PID 85068, filho de 85050. Os outros 28 têm como pai o supervisor do ambiente do agente, PID 21433, e foram iniciados entre 08:49 e 09:01. O adaptador inicia `pactl subscribe` e encerra com `os._exit(0)` quando a entrada padrão fecha, sem encerrar esse processo filho.

O adaptador reinicia com espera progressiva de 1 a 15 segundos. O teste da Fase 02 registrou recuperação após encerrar o adaptador.

Monitor disponível: HDMI-A-1, 1920 × 1080, escala 1,00, 74,973 Hz. Há apenas um monitor conectado.

## 8. Desempenho antes da Fase 03

Medição de 10 segundos em `IDLE`, mesma máquina, ilha 0.2.0:

| Processo | CPU | RSS |
|---|---:|---:|
| Quickshell | 0,4% | 221,8 MiB |
| Adaptador | 0,0% | 41,2 MiB |

Medições da Fase 02 em `/tmp/rice-island-phase02/perf/measurements.json`:

| Cenário | Quickshell CPU | Quickshell RSS | Adaptador RSS |
|---|---:|---:|---:|
| IDLE em repouso, 10 s | 0,3% | 217,4 MiB | 41,1 MiB |
| Mídia em COMPACT, 3 s | 1,0% | 217,9 MiB | 41,1 MiB |
| Player expandido durante reprodução, 10 s | 3,5% | 217,3 MiB | 41,1 MiB |
| Player expandido com letras abertas, 8 s | 2,5% | 217,5 MiB | 41,1 MiB |
| Transições consecutivas, 8,35 s | 6,35% | 217,0 MiB | 41,1 MiB |
| Cem eventos de volume, 3,97 s | 8,31% | 217,1 MiB | 41,1 MiB |

O temporizador de expiração do coordenador usa intervalo de 50 ms enquanto existe evento ativo ou fila.

## 9. Skills e wiki

`ui-ux-pro-max` foi lida em `/home/gaab/.agents/skills/ui-ux-pro-max/SKILL.md`. A geração de sistema de design para “desktop control center tabs connectivity media system activity dark compact” recomendou o padrão Video-First Hero, o estilo Vibrant & Block-based, as cores `#E11D48`, `#FB7185` e `#2563EB` e fundo `#FFF1F2`. Essa recomendação altera a identidade visual aprovada e não será aplicada. A consulta de UX destacou movimento reduzido, navegação por teclado e foco visível. As diretrizes também pedem alvos de 44 × 44, rótulos para controles e navegação previsível.

`unslop` foi lida em `/home/gaab/.cursor/skills/unslop/SKILL.md`, e `references/signs.md` foi consultado. A interface existente usa superfícies neutras, fonte Inter e ícones vetoriais. A direção visual permanece a da Fase 01. Os novos elementos devem usar os mesmos tokens, espaçamento em múltiplos de 4 e estados de foco visíveis.

A busca e o scout da wiki para RICE Island e conectividade retornaram `no_hits`, com recuperação degradada porque o modelo de embeddings estava ausente.

## 10. Plano técnico

1. Manter a superfície, os três estados, a geometria, as durações e os tokens.
2. Organizar o estado expandido com cabeçalho, cinco tabs e conteúdo da tab ativa.
3. Reutilizar `MediaPanel`, a capa compartilhada, os controles de mídia e o estado de áudio da Fase 02.
4. Criar um modelo de navegação testável que escolha a tab pela origem da expansão e preserve a tab durante interações.
5. Acrescentar aos eventos as classes P0 a P3, o contexto, a chave de deduplicação, o agrupamento e a proteção contra starvation, preservando a ordem de apresentação compacta exigida pelos testes da Fase 02.
6. Consultar os providers pela API local do Core, com lista fechada de operações. Executar ações que exigem confirmação somente depois da confirmação na interface.
7. Mostrar como indisponíveis Wi-Fi sem hardware, Bluetooth sem adaptador, bateria ausente, downloads sem provider e ações sem suporte.
8. Encerrar o processo `pactl subscribe` junto com o adaptador.
9. Atualizar dados por sinais e por solicitações ligadas à abertura do painel, sem consulta frequente em `IDLE`.
10. Validar contratos, regressões, falhas, desempenho e a interface no ambiente gráfico.
