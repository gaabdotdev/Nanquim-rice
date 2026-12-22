# Auditoria inicial — RICE Island, Fase 02

Data: 2026-12-21. Repositório: `/home/gaab/Documentos/gitHub/RICE`. Branch `customization`, HEAD `51d49a8`.

Esta auditoria foi feita antes das alterações da Fase 02. Ela registra o que existe no repositório e no ambiente. Funcionalidades apenas planejadas não são tratadas como existentes.

## 1. Estado do repositório

| Item | Observado |
|---|---|
| Versão do RICE Core | `rice 0.2.0`, confirmada por `./rice --version` e `rice --version` |
| Versão da ilha | `0.1.0`, em `rice-experience/island/VERSION` |
| Alterações não commitadas | `M core/rice_core/cli/platform_commands.py` e `?? rice-experience/`, herdadas da Fase 01 |
| Commits recentes | `51d49a8 Changes`, `4dfdba7 Changes`, `578cf2a Changes`, `0b98da3 Changes`, `c36de78 Firt commit` |

Nenhum commit foi criado pela Fase 01.

## 2. Fase 01

A implementação está em `rice-experience/island/`.

- A entrada é `shell.qml`.
- `app/shell/IslandWindow.qml` cria um único `PanelWindow` no nível overlay, com namespace `rice-island`.
- A máquina de estados está em `core/statemachine/`.
- A geometria está em `core/geometry/`.
- As transições estão em `core/transitions/`.
- Os eventos simulados estão em `core/events/EventModel.js` e `core/events/MockEventController.qml`.
- O conteúdo compacto demonstrativo está em `components/compact/CompactContent.qml`.
- O conteúdo expandido demonstrativo, com Connectivity, Media, System e Activity, está em `components/expanded/ExpandedContent.qml`.
- A documentação está em `rice-experience/island/docs/`.

A arquitetura da Fase 01 registra que a ilha não consulta a API local do Core e que os eventos vêm do simulador local.

O relatório da Fase 01 registra as interações com eventos reais de ponteiro e teclado como `NOT_TESTED`. O repositório não contém registro de aprovação da Fase 01 pelo usuário. A especificação da Fase 02 descreve a Fase 01 como implementada e aprovada; essa aprovação não foi encontrada nos arquivos.

### Regressão executada antes das alterações

`bash rice-experience/island/scripts/validate.sh` terminou com código 0 em 2026-12-21:

| Suíte | Resultado |
|---|---|
| Máquina de estados | 70 aprovados, 0 falhas |
| Geometria | 106 aprovados, 0 falhas |
| Eventos | 121 aprovados, 0 falhas |
| Compilação da CLI da ilha e de `platform_commands.py` | Aprovada |
| Sintaxe QML | Aprovada |
| Integração em execução | 54 aprovados, 0 falhas |

A ilha da Fase 01 estava em execução, PID 33478, em `IDLE`, com uma camada `rice-island`.

### Geometria e tokens da Fase 01

| Estado | Dimensão |
|---|---|
| `IDLE` | 30 × 30, raio 15, margem superior 15 |
| `COMPACT` | 540 × 30, raio 15 |
| `EXPANDED` | largura `min(600, largura da tela − 30)`, raio 26 |

Cores: fundo `#050505`, fundo alternativo `#111111`, superfície `#1A1A1A`, texto `#F5F5F5`, secundário `#A1A1A1`, discreto `#707070`, borda `#14FFFFFF`, seleção `#20FFFFFF`. Fonte: Inter.

Durações: 220, 200, 290, 250, 350 e 320 ms.

### Eventos simulados da Fase 01

`EventModel.js` reconhece `volume.changed`, `volume.muted`, `notification.received`, `media.track.changed`, `media.playback.changed`, `device.connected`, `device.disconnected`, `system.task.completed` e `system.task.failed`.

O modelo possui identificador, tipo, timestamp, prioridade, payload, duração, estado, chave de agrupamento e expiração. Não possui origem, identificador de correlação separado nem os nomes `audio.volume.changed`, `audio.mute.changed`, `media.metadata.updated`, `media.position.updated`, `notification.updated`, `notification.closed`, `system.service.available` e `system.service.unavailable`.

O payload simulado recebe `mock: true`. O histórico guarda até 30 eventos. A fila não possui limite explícito.

O comando IPC `simulate` atribui prioridade `CRITICAL` por padrão, para que a simulação solicitada seja exibida.

## 3. RICE Core e API local

O daemon está em execução:

| Item | Valor |
|---|---|
| PID | 27498 |
| Socket | `/run/user/1000/rice/rice.sock`, modo `0600` |
| Modo | `system` |
| Versão do backend | 0.2.0 |
| Protocolo | JSON-RPC 2.0, uma mensagem JSON por linha |

O contrato `shared/contracts/api/api-v1.json` contém 187 operações, incluindo:

- mídia: `media.status`, `media.players`, `media.artwork`, `media.lyrics`, `media.play`, `media.pause`, `media.play-pause`, `media.next`, `media.previous`, `media.stop`, `media.seek`, `media.volume`;
- áudio: `audio.status`, `audio.volume`, `audio.mute`, `audio.set-default`;
- notificações: `notifications.status`, `notifications.history`, `notifications.dnd`, `notifications.send`, `notifications.clear`, `notifications.restore`, `notifications.start`;
- eventos: `events.list`, `events.persisted`, `events.status`, `events.subscribe`, `events.unsubscribe`.

Chamadas JSON-RPC diretas ao socket confirmaram que `media.status`, `media.players` e `audio.status` respondem.

O modo simulado do Core fica em `core/rice_core/sandbox/mock.py` e usa `$XDG_RUNTIME_DIR/rice/mock/rice.sock`. Os comandos são `rice dev mock start|stop|status|scenarios|reset|events|emit|scenario`. As fixtures estão em `shared/fixtures/mock/scenarios.json`.

## 4. Eventos do Core

O contrato de `core/rice_core/events/schema.py` e `shared/contracts/events/events-v1.json` inclui:

- `media.track.changed`;
- `media.playback.started`, `media.playback.paused`, `media.playback.resumed`, `media.playback.stopped`;
- `media.player.appeared`, `media.player.disappeared`;
- `notification.received`, `notification.closed`;
- `session.locked`, `session.unlocked`;
- `system.service.failed`.

Não estão no contrato: `media.playback.changed`, `media.metadata.updated`, `media.position.updated`, `audio.volume.changed`, `audio.mute.changed`, `notification.updated`, `system.service.available` e `system.service.unavailable`.

O evento do Core possui `id`, `name`, `source`, `timestamp` e `payload`. O Event Engine acrescenta `sequence`, `schema_version`, `occurred_at` e `correlation_id`.

O adaptador D-Bus está em `core/rice_core/events/adapters/dbus_sources.py`. Ele acompanha MPRIS e tenta monitorar chamadas `Notify`. O payload de `notification.received` desse adaptador contém `app_name`, `replaces_id`, `summary` e, quando presente, `urgency`. Ele não inclui o corpo nem o ícone.

O observador da v0.1 está parado:

```text
running: false
socket: /run/user/1000/rice/events.sock
socket_present: false
```

`events.status` do daemon informou `bridge.socket_connected: false`, `bridge.imported: 0` e nenhuma assinatura. A unidade `rice-events.service` não foi encontrada por `systemctl --user`. `rice events list --name media. --limit 5` retornou uma lista vazia.

Consequência: uma assinatura em `events.subscribe` do daemon não recebe, no estado atual, os eventos MPRIS e de notificação produzidos pelo observador parado.

## 5. Mídia

O módulo está em `modules/media/`.

| Arquivo | Função |
|---|---|
| `python/mpris.py` | Lista players, lê propriedades, escolhe o player e envia comandos MPRIS |
| `python/artwork.py` | Cache de capas em `$XDG_CACHE_HOME/rice/media/artwork`, limite de 5 MiB por imagem e 100 MiB no cache |
| `python/lyrics.py` | Provider LRCLIB, cache em `$XDG_CACHE_HOME/rice/media/lyrics`, correspondência `match-v2` e leitura de LRC |
| `python/spotify.py` | Spotify Web API opcional |
| `config/media.yaml` | Player preferido vazio, capas, letras e Spotify |

`mpris.choose()` usa o player preferido quando informado. Sem preferência, escolhe o primeiro player com estado `Playing`; se nenhum estiver tocando, escolhe o primeiro da lista ordenada. `playerctld` é excluído.

`media seek` aceita deslocamento relativo em segundos ou posição absoluta com prefixo `@`. A posição absoluta usa `SetPosition` e exige `mpris:trackid`.

Players observados no D-Bus da sessão:

- `org.mpris.MediaPlayer2.brave.instance19662`, pertencente ao Brave, PID 19662;
- `org.mpris.MediaPlayer2.playerctld`, apenas ativável.

`rice media players --json` informou um player, `brave.instance19662`, com estado `playing`. O processo do Spotify não estava em execução, e `rice media spotify status --json` informou `mpris_players: []` e `authorized: false`.

A capa retornada por `media.status` para o Brave tinha 150 × 83 pixels, portanto não era quadrada.

O Quickshell 0.3.0 contém os módulos `Quickshell.Services.Mpris` e `Quickshell.Services.Pipewire`.

## 6. Áudio

PipeWire 1.4.2, WirePlumber 0.5.8, `pipewire-pulse` e o filtro de cadeia estavam em execução.

`rice audio status --json` informou:

- serviços `pipewire`, `pipewire-pulse` e `wireplumber` ativos;
- servidor `PulseAudio (on PipeWire 1.4.2)`;
- saída padrão `alsa_output.pci-0000_0c_00.6.analog-stereo`;
- uma saída, inicialmente com volume 0,40 e sem mute.

Uma consulta posterior pela API local mostrou volume 0,5. A causa dessa mudança não foi determinada, e os testes desta fase não devem alterar o volume real.

`pactl subscribe` permaneceu ativo até o limite de tempo do teste, sem erro. Ele pode fornecer mudanças de saída como fluxo de eventos.

`modules/devices/python/commands.py` consulta dispositivos e volume com `wpctl`.

## 7. Notificações

`org.freedesktop.Notifications` pertence ao mako, PID 19270, executável `/home/gaab/.local/opt/mako-notifier/usr/bin/mako`, iniciado por `/home/gaab/.local/bin/mako`.

`rice notifications status --json` informou `daemon_registered: true`, modo `default` e modo não perturbe desativado. `dunst` e `swaync` não estão instalados.

A configuração `modules/notifications/config/mako/config` define `default-timeout=5000`, `max-visible=5` e `group-by=app-name`. No modo não perturbe, as notificações ficam invisíveis.

O histórico do mako continha 5 linhas de texto.

O Quickshell contém `Quickshell.Services.Notifications` e a mensagem `Could not register notification server at org.freedesktop.Notifications, presumably because one is already registered.` Esse módulo tenta registrar um servidor de notificações. Ele não deve ser instanciado enquanto o mako for o proprietário.

`dbus-monitor --session` iniciou no barramento da sessão e recebeu os sinais de aquisição do próprio nome. A observação das chamadas dirigidas ao mako ainda precisa ser verificada com uma notificação de teste.

`LockedHint=no` na sessão 5. Nenhum processo `hyprlock`, `swaylock` ou `gtklock` estava em execução.

## 8. CLI

`rice island` é encaminhado por `core/rice_core/cli/platform_commands.py` para `rice-experience/island/scripts/island_cli.py`.

Comandos existentes:

```text
rice island start
rice island stop
rice island status
rice island restart
rice island dev state idle|compact|expanded
rice island dev simulate volume|volume-muted|notification|media|device|task-completed|task-failed
rice island dev transitions
rice island dev reset
rice island dev cancel [id]
rice island dev tall on|off
rice island dev reduced-motion on|off
```

O autocompletar lista `start`, `stop`, `status`, `restart` e `dev`.

Não existem `rice island media ...` nem `rice island media lyrics status`.

## 9. Deployment e recuperação

O deployment do RICE registra links gerenciados em `/home/gaab/.local/state/rice/deployment/manifest.json`. A ilha é iniciada manualmente com `rice island start` e não possui inicialização automática.

O backup da Fase 01 está em `/home/gaab/.rice-backups/rice-island-phase01-20261221-083458/`, com `ROLLBACK.md` e `SHA256SUMS`.

`rice deployment verify` terminou anteriormente com código 5 por causa do conflito externo de `~/.config/hypr/hyprland.lua`, conforme a memória do projeto. Esse conflito não pertence à ilha.

## 10. Versões do ambiente

| Componente | Versão |
|---|---|
| Quickshell | 0.3.0, revisão `b66495fcc5022681b56b61f928c7acbe910e722c` |
| Qt | `libqt6core6t64` 6.8.2+dfsg-9+deb13u2; `qml6-module-qtquick` 6.8.2+dfsg-7 |
| Hyprland | 0.55.2 |
| PipeWire | 1.4.2 |
| WirePlumber | 0.5.8 |
| PulseAudio client `pactl` | 17.0 |
| Monitor | HDMI-A-1, 1920 × 1080, escala 1,00, 74,973 Hz |

Dependências Python disponíveis: `dbus` 1.4.0, PyGObject e Pillow 11.1.0. `playerctl`, `dbus-monitor`, `gdbus` e Node estão instalados.

## 11. Mock Mode da ilha

O Mock Mode da Fase 01 é acionado por `rice island dev simulate`. Ele altera somente o conteúdo e o estado da ilha. A Fase 02 deve mantê-lo e impedir que comandos de simulação executem ações reais de reprodução ou volume.

## 12. Skills

| Skill | Situação |
|---|---|
| `ui-ux-pro-max` | Lida integralmente em `/home/gaab/.agents/skills/ui-ux-pro-max/SKILL.md` |
| `unslop` | Lida integralmente em `/home/gaab/.cursor/skills/unslop/SKILL.md`, junto com `references/signs.md`, `references/tokens.md`, `references/visuals.md` e o início de `references/effects.md` |

O procedimento de `ui-ux-pro-max` pede a geração de um sistema de design com `--design-system`. A consulta `music player desktop media compact notification volume dark minimal` recomendou o estilo Dark Mode (OLED), as cores `#1E1B4B`, `#4338CA` e `#22C55E`, e as fontes Righteous e Poppins. Essa recomendação alteraria a paleta e a tipografia aprovadas na Fase 01 e não será aplicada.

A consulta de UX sobre player, acessibilidade, truncamento, progresso e movimento reduzido destacou respeito ao movimento reduzido, truncamento com reticências, moderação de animações, texto alternativo e mensagens de erro anunciáveis.

O procedimento de `unslop` pede auditoria pelos sinais de `references/signs.md` e determina que, quando não há slop, refinamentos sejam apenas sugeridos e aplicados com concordância do usuário. Ele também pede espera antes de mudar a direção visual. A governança da Fase 02 congela a baseline da Fase 01, então a revisão será usada para identificar problemas sem alterar a direção aprovada.

## 13. Wiki

`ground.sh scout "RICE Island Phase 02 media notifications volume" GaabOS` e `ground.sh search "RICE Island media MPRIS lyrics" GaabOS` retornaram `no_hits`, com confiança baixa e recuperação degradada porque o modelo de embeddings estava ausente. A leitura direta de `/home/gaab/Documentos/gitHub/karpathyWiki/GaabOS/log.md` encontrou os registros da Fase 01, do módulo de mídia, das letras e das notificações.

## 14. Lacunas relevantes para a implementação

1. O observador de eventos do Core está parado, então os eventos MPRIS e de notificação não chegam à API local.
2. O Core não define eventos de volume, mute, posição, atualização de notificação nem disponibilidade de serviço.
3. O evento de notificação do Core não inclui corpo e ícone.
4. O Spotify não estava em execução.
5. A apresentação visual definitiva das letras depende de aprovação.
6. O indicador discreto de reprodução no estado compacto depende de aprovação.
7. Refinamentos visuais adicionais do volume devem ser propostos para aprovação.
8. As interações reais de entrada da Fase 01 permanecem `NOT_TESTED`.
