# 07 — Preparação para integração com a futura camada visual

Prioridade: P1.

Resultado: **PASS com limitações documentadas**.

Os clientes de teste sem interface gráfica consumiram as interfaces existentes do Core. Nenhuma interface visual foi criada.

## Interfaces existentes

| Interface | Local | Formato | Estado |
|---|---|---|---|
| CLI JSON | `rice <comando> --json` | Envelope JSON | Disponível |
| Eventos armazenados | `~/.local/state/rice/events/events.jsonl`, modo 0600 | JSON Lines | Disponível; 10 eventos após os testes |
| Consulta de eventos | `rice events --json` | Lista JSON | Disponível |
| Acompanhamento de eventos | `rice events --follow --json` | JSON Lines na saída padrão | Disponível; lê o arquivo de eventos |
| Socket de eventos | `$XDG_RUNTIME_DIR/rice/events.sock`, modo 0600, diretório 0700 | JSON Lines | Disponível enquanto `rice events watch` está em execução |
| IPC do Hyprland | Usado internamente pelo Core | Socket do Hyprland | Disponível |
| D-Bus | Usado pelos adaptadores de mídia, rede, energia, serviços, notificações e sessão | D-Bus | Adaptadores inscritos durante a execução do observador |
| Schemas em arquivos | `core/schemas`, `shared/contracts`, `shared/schemas` | Diretórios vazios | NOT_CONFIGURED |
| Servidor TCP | Não existe | — | NOT_APPLICABLE |

### Envelope JSON

```json
{
  "ok": true,
  "command": "health",
  "exit_code": 0,
  "message": null,
  "data": {}
}
```

| Código | Significado |
|---:|---|
| 0 | Sucesso |
| 1 | Erro |
| 2 | Uso inválido |
| 3 | Indisponível |
| 4 | Confirmação necessária |
| 5 | Conflito |

## Dados disponíveis

| Informação | Comando | Campo | Tipo observado | Disponibilidade |
|---|---|---|---|---|
| CPU | `rice health --json` | `data.cpu` | objeto: modelo, núcleos, uso, frequência, carga, temperaturas | Disponível |
| RAM | `rice health --json` | `data.memory` | objeto: total, usada, disponível, swap, pressão | Disponível |
| GPU | `rice health --json` | `data.gpu` | lista: uso, VRAM, clocks, temperaturas | Disponível |
| Temperatura | `rice health --json` | `data.temperatures`, `data.cpu.temperatures`, `data.gpu[].temperatures` | listas | Disponível |
| Bateria | `rice health --json` | `data.battery` | objeto com `present` | Campo disponível; `present: false` nesta máquina |
| Armazenamento | `rice health --json` | `data.storage` | objeto | Disponível; SMART `NOT_AVAILABLE` |
| Rede | `rice network status --json` | `state`, `connectivity`, `devices`, `default_route`, `dns` | objeto | Disponível |
| Interface conectada | `rice network status --json` | `default_route.device`, `devices[].state` | texto | Disponível; rota padrão por `enp8s0` |
| Latência | `rice network ping <destino> --json` | `rtt_min_ms`, `rtt_avg_ms`, `rtt_max_ms`, `jitter_ms` | números | Disponível sob demanda; ausente em `network status` |
| Música, artista, álbum | `rice media status --json` | `track`, `artist`, `artists`, `album` | texto e lista | Disponível quando há player MPRIS |
| Capa | `rice media status --json` | `artwork` | objeto: `available`, `local_path`, `format`, dimensões | Disponível |
| Progresso | `rice media status --json` | `position_ms`, `duration_ms` | inteiros | Disponível |
| Estado do player | `rice media status --json` | `status`, `player`, `identity`, `volume` | texto e número | Disponível |
| Workspaces | `rice workspace list --json` | `active`, `workspaces` | objeto e lista | Disponível |
| Monitores | `rice workspace monitors --json` | lista | nome, resolução, frequência, escala | Disponível |
| Janelas | `rice hyprland windows --json` | lista | endereço, classe, título, workspace, floating, monitor | Disponível |
| Notificações | `rice notifications status --json` | `daemon_registered`, `daemon`, `do_not_disturb` | objeto | Disponível após a correção; código 0 e `daemon_registered: true`. No início da auditoria, código 3 |
| Serviços | `rice services status --json` | `user_services`, `dbus_session`, `polkit_agents`, `lock` | objeto | Disponível |
| Áudio | `rice audio status --json` | `services`, `default_sink`, `default_source`, `sinks`, `sources` | objeto | Disponível |
| Módulos | `rice modules status --json` | lista | nome, versão, estado, erros | Disponível; 14 módulos |
| Terminal | `rice terminal status --json` | `command`, `exit_code`, `stdout`, `stderr` | objeto | Disponível como texto em `stdout`; sem campos estruturados |
| Energia | `rice power status --json` | `active_profile`, `power`, `backlight`, `suspend` | objeto | Disponível |

A latência medida para o gateway `192.168.1.1`, com 2 pacotes, teve média de 0,548 ms no cliente de teste.

## Eventos

Cada evento possui:

| Campo | Tipo |
|---|---|
| `id` | texto |
| `name` | texto |
| `source` | texto |
| `timestamp` | texto ISO 8601 |
| `payload` | objeto |

Nomes definidos em `core/rice_core/events/schema.py`:

```text
workspace.changed
monitor.changed
window.focus.changed
window.opened
window.closed
network.connected
network.disconnected
network.signal.changed
network.state.changed
media.track.changed
media.playback.started
media.playback.paused
media.playback.resumed
media.playback.stopped
media.player.appeared
media.player.disappeared
battery.low
battery.charging
battery.changed
power.profile.changed
device.connected
device.disconnected
notification.received
notification.closed
system.service.failed
session.locked
session.unlocked
context.changed
terminal.event
```

Os oito exemplos citados na missão estão definidos no schema.

Eventos observados no arquivo durante a auditoria: `window.focus.changed`, `window.opened` e `workspace.changed`.

Os demais nomes estão definidos e possuem adaptadores no código, mas não foram emitidos durante esta auditoria. A emissão deles em condições reais fica NOT_TESTED.

`notification.received` depende do monitoramento das chamadas de notificação. O daemon mako passou a receber as notificações de teste. A emissão de `notification.received` no arquivo de eventos não foi observada, porque o observador de eventos estava parado durante esses envios. Resultado: NOT_TESTED.

## Clientes de teste

Cliente: `tests/integration/clients/rice_client.py`.

Testes: `tests/integration/test_visual_clients.py`.

```bash
python3 tests/integration/clients/rice_client.py all
python3 tests/integration/clients/rice_client.py event-socket
python3 -m unittest tests.integration.test_visual_clients
```

| Cliente | Resultado |
|---|---|
| Estado do sistema | PASS |
| Rede | PASS |
| Now Playing | PASS |
| Workspaces | PASS |
| Monitores | PASS |
| Janelas | PASS |
| Notificações | PASS; na consulta final, código 0 e daemon registrado |
| Serviços | PASS |
| Módulos | PASS |
| Terminal | PASS |
| Áudio | PASS |
| Estado dos eventos | PASS |
| Latência | PASS; 0,548 ms |
| Eventos armazenados | PASS; registros com os cinco campos do contrato |
| Socket sem observador | `NOT_AVAILABLE`; duas tentativas de conexão |
| Socket com observador temporário | PASS; 4 eventos recebidos: `window.focus.changed` e `workspace.changed`; duas conexões; modo do socket `0o600` |
| Reconexão | PASS; cliente reconectou ao socket de teste e recebeu um evento em cada conexão |
| Timeout de leitura | PASS; socket silencioso encerrou a leitura no tempo definido |
| Timeout de comando | PASS; `TIMEOUT` informado |
| Ausência de dados | PASS; no início da auditoria, as notificações indisponíveis retornaram código 3 e mensagem. O socket ausente também retornou `NOT_AVAILABLE` |
| Permissões | Socket de eventos com modo `0600`; arquivo de eventos com modo `0600` |

Os 5 testes de `tests/integration/test_visual_clients.py` passaram.

O observador temporário foi executado com `rice events watch --duration 10`. Ele terminou sozinho. Ao final, `rice events status` informou `running: false` e `socket_present: false`. O serviço `rice-events.service` permaneceu inativo.

Durante essa execução, os adaptadores informaram:

| Adaptador | Estado |
|---|---|
| Hyprland | Conectado |
| MPRIS | Inscrito |
| NetworkManager | Inscrito |
| UPower | Inscrito |
| power-profiles-daemon | Inscrito |
| systemd | Inscrito |
| Notificações | Monitorando chamadas `Notify` |
| Sessão | Inscrito em `org.freedesktop.ScreenSaver.ActiveChanged` |
| udev | Ativo |

## Contrato mínimo para futuras interfaces

Uma interface visual pode:

1. Consultar dados com os comandos JSON da tabela de dados.
2. Ler o envelope e verificar `ok` e `exit_code`.
3. Tratar código 3 como indisponibilidade.
4. Ler eventos armazenados com `rice events --json`.
5. Receber eventos em tempo real pelo socket Unix enquanto o observador estiver ativo.
6. Enviar ações pelos comandos existentes do RICE, como `rice workspace switch`, `rice media` e `rice audio`.

Pendências arquiteturais:

| Pendência | Efeito |
|---|---|
| Observador de eventos parado por padrão e `rice-events.service` não instalado | Eventos em tempo real pelo socket só existem enquanto o observador é executado |
| Diretórios de schemas vazios | Os contratos estão no código e nesta documentação, sem arquivos de schema separados |
| `rice terminal status --json` devolve a saída textual do `rice-terminal` | A interface precisa interpretar texto para obter o estado do terminal |
| Latência ausente de `rice network status` | A latência exige `rice network ping` |
| `rice status --json` informa `managed_files: 3` | A contagem consolidada de 83 está em `rice deployment status --json` |

Essas pendências não foram transformadas em novos módulos.
