# Auditoria do ambiente — RICE Island, Etapa 01

Data da auditoria: 2026-12-20, por volta de 22:36–22:38 (UTC−3).

## Repositório

| Item | Observação |
|---|---|
| Diretório | `/home/gaab/Documentos/gitHub/RICE` |
| Repositório Git | Sim |
| Branch | `customization` |
| HEAD no início | `51d49a8` |
| Estado inicial | Sem alterações pendentes |
| Versão do RICE Core | `0.2.0`, em `core/rice_core/__init__.py` e em `./rice --version` |
| `rice-experience/` antes desta etapa | Ausente |

O README descreve o RICE como infraestrutura operacional do desktop Debian com Hyprland e Kitty. `docs/ROADMAP.md` reserva barra, launcher, wallpaper, Dynamic Island, widgets, temas e efeitos visuais para a etapa visual posterior à infraestrutura.

## Plataforma e sessão

| Item | Observação |
|---|---|
| Sistema | Linux `6.12.88+deb13-amd64`, Debian 13 |
| Sessão | Wayland, `WAYLAND_DISPLAY=wayland-1`, `XDG_CURRENT_DESKTOP=Hyprland` |
| Hyprland | 0.55.2, commit `39d7e209c79d451efab1b21151d5938289da838d`, tag `v0.55.2` |
| Quickshell | 0.3.0, revisão `b66495fcc5022681b56b61f928c7acbe910e722c`, em `/usr/local/bin/quickshell`; `qs` é link para esse binário |
| Qt | 6.8.2 |
| Qt Quick / QML | `qml6-module-qtquick` 6.8.2, `libqt6qml6` 6.8.2 |
| Qt Wayland | `qt6-wayland` 6.8.2 |
| Ferramentas QML | `/usr/lib/qt6/bin/qmllint`, `/usr/lib/qt6/bin/qmltestrunner`, `/usr/lib/qt6/bin/qmlformat` |
| Captura | `grim`, `wf-recorder`, `ffmpeg` |
| Instâncias Quickshell | Nenhuma em execução no momento da auditoria |
| `~/.config/quickshell` | Ausente |

A documentação do Quickshell usada como referência é a da versão 0.3.0, igual à versão instalada:

- https://quickshell.org/docs/v0.3.0/types/Quickshell/PanelWindow/
- https://quickshell.org/docs/v0.3.0/types/Quickshell.Wayland/WlrLayershell/
- https://quickshell.org/docs/v0.3.0/types/Quickshell.Wayland/WlrKeyboardFocus/
- https://quickshell.org/docs/v0.3.0/types/Quickshell/Region/
- https://quickshell.org/docs/v0.3.0/types/Quickshell/QsWindow/
- https://quickshell.org/docs/v0.3.0/types/Quickshell.Io/IpcHandler/
- https://quickshell.org/docs/v0.3.0/types/Quickshell.Hyprland/HyprlandFocusGrab/

Recursos confirmados nessa documentação e no binário instalado:

- `PanelWindow` com `anchors`, `margins`, `exclusiveZone`, `exclusionMode` e `focusable`.
- `WlrLayershell.layer`, `WlrLayershell.namespace` e `WlrLayershell.keyboardFocus`, com os valores `None`, `OnDemand` e `Exclusive`.
- `QsWindow.mask`, descrito como máscara de passagem de cliques, aceitando `Region`.
- `Region` com geometria própria ou vinculada a um `Item`, raio de cantos e interseções.
- `IpcHandler`, acessível por `qs ipc call`.
- `HyprlandFocusGrab`, que emite `cleared` quando uma área fora das janelas listadas recebe clique ou toque.
- `ExclusionMode.Ignore`, que ignora zonas exclusivas de outras camadas e não permite definir uma zona exclusiva.

## Monitores e escala

`hyprctl monitors -j` mostrou um único monitor:

| Propriedade | Valor |
|---|---|
| Nome | `HDMI-A-1` |
| Descrição | LG Electronics LG FULL HD |
| Resolução | 1920 × 1080 |
| Frequência | 74,973 Hz |
| Posição | 0, 0 |
| Escala | 1,00 |
| Transformação | 0 |
| Focado | Sim |
| Área reservada | `[0, 0, 0, 0]` |
| VRR | Ativo |

A configuração de monitores do repositório, em `modules/hyprland/config/monitors/detection.lua`, usa modo preferido, posição automática e escala 1.0.

`GDK_SCALE=1`. `QT_SCALE_FACTOR` estava vazio.

Não havia segundo monitor conectado. O suporte a múltiplos monitores e a resolução 2560 × 1440 não podem ser observados fisicamente neste ambiente. As resoluções 1366 × 768 e 2560 × 1440 podem ser verificadas pelo cálculo de geometria com dimensões simuladas.

As camadas do Hyprland em `HDMI-A-1` estavam vazias nos níveis background, bottom, top e overlay. O processo `mako` estava em execução.

## API local e modo simulado

A API local está implementada no RICE Core 0.2.0. Ela usa JSON-RPC 2.0 sobre socket Unix, com uma mensagem JSON por linha. O socket do sistema é `$XDG_RUNTIME_DIR/rice/rice.sock`. O socket simulado é `$XDG_RUNTIME_DIR/rice/mock/rice.sock`.

No início da auditoria:

- `rice daemon status` informou que o daemon do sistema estava parado e que o socket não existia.
- `rice dev mock status` informou que o modo simulado estava parado.
- As unidades `rice-daemon.service`, `rice-daemon.socket`, `rice-daemon-mock.service`, `rice-daemon-mock.socket` e `rice-events.service` não foram encontradas pelo systemd do usuário.

`rice api call rpc.hello --json` respondeu:

| Campo | Valor |
|---|---|
| Protocolo | JSON-RPC 2.0 |
| Versão da API | 1 |
| Versão do schema | 1 |
| Versão do backend | 0.2.0 |
| Modo | system |

Essa chamada iniciou o processo `rice-daemon --idle-timeout 900.0`, PID 1818649, às 22:36:39. O daemon estava parado antes dessa consulta.

O modo simulado está documentado em `docs/platform/UI-SANDBOX.md`. Ele é iniciado com `rice-daemon --mock` e usa fixtures de `shared/fixtures/mock/scenarios.json`. Os comandos existentes são:

```bash
rice dev mock start
rice dev mock stop
rice dev mock status
rice dev mock scenarios
rice dev mock scenario network ethernet
rice dev mock emit media.track.changed
rice dev mock events
rice dev mock reset
```

Os eventos simulados documentados incluem `media.track.changed`, `media.playback.started`, `media.playback.paused`, `network.connected`, `network.disconnected`, `battery.low` e `system.service.failed`.

O contrato `shared/contracts/events/events-v1.json` inclui `device.connected`, `device.disconnected`, `media.track.changed`, `media.playback.paused`, `media.playback.started`, `notification.received` e `system.service.failed`. Ele não lista `volume.changed`, `volume.muted`, `media.playback.changed`, `system.task.completed` nem `system.task.failed`. Esses nomes são usados pela simulação local da ilha, conforme a especificação da Etapa 01.

O schema `shared/schemas/events/event.json` exige `id`, `sequence`, `name`, `schema_version`, `occurred_at`, `timestamp`, `source` e `payload`.

## CLI

O comando `rice` aponta para o executável do repositório. Os comandos da plataforma são tratados por `core/rice_core/cli/platform_commands.py`, antes do encaminhamento ao daemon. A lista `PLATFORM_COMMANDS` contém `daemon`, `api`, `state`, `jobs`, `workflow`, `observability`, `dev`, `completion`, `palette` e `operations`.

Não existia o comando `rice island`.

## Histórico de Dynamic Island

O log `/home/gaab/Documentos/gitHub/karpathyWiki/GaabOS/log.md` registra uma Dynamic Island anterior em Quickshell, do rice Noctis. Em 2026-12-20, essa configuração foi movida para `~/.rice-backups/rice-reset-20261220-131457/removed/` durante o reset para o Hyprland mínimo. Uma cópia anterior está em `/home/gaab/.rice-backups/noctis-before-remove-panacea-20261220-125112/config/quickshell/island/`.

Essa implementação anterior usava `PanelWindow`, `WlrLayershell.layer: WlrLayer.Overlay`, `exclusiveZone: -1`, `WlrKeyboardFocus.None` e `mask` com `Region`. Ela também integrava MPRIS, PipeWire, notificações e outros serviços. A Etapa 01 não reutiliza essas integrações e não restaura essa configuração.

A busca da wiki por “RICE Island” retornou `no_hits`, com recuperação BM25 degradada porque o modelo de embeddings estava indisponível. O log do GaabOS foi lido diretamente.

## Restrições consideradas

- O módulo Kitty não será modificado.
- A identidade visual global do Hyprland não será alterada.
- Nenhuma regra global de camada será adicionada ao Hyprland.
- A inicialização automática permanente não será configurada.
- A sessão do Hyprland não será reiniciada.
- Os serviços do Core não serão alterados.
- O conteúdo da Etapa 02 não será implementado.

## Conclusão da auditoria

Quickshell 0.3.0 está instalado e oferece Layer Shell, máscara de entrada, IPC e detecção de clique externo pelo protocolo de foco do Hyprland. Essa combinação atende à superfície persistente pedida para a Etapa 01. Não há incompatibilidade observada que justifique outra tecnologia.
