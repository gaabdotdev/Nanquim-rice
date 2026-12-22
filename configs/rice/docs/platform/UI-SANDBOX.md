# UI Sandbox — modo simulado

O modo simulado permite consultar estados e eventos sem depender do hardware ou dos serviços reais. Ele usa os mesmos métodos, schemas e envelopes do backend do sistema.

## Isolamento

O daemon simulado é iniciado com `rice-daemon --mock`.

| Recurso | Modo simulado |
|---|---|
| Socket | `$XDG_RUNTIME_DIR/rice/mock/rice.sock` |
| Banco | `$XDG_STATE_HOME/rice/mock/rice-mock.db` |
| Estado, cache, configuração e dados | `$XDG_STATE_HOME/rice/mock/xdg/` |
| Barramento D-Bus | endereço inexistente |
| Hyprland | `HYPRLAND_INSTANCE_SIGNATURE` removida |
| `PATH` | diretório vazio |
| Eventos | Event Engine próprio, sem a ponte dos eventos da v0.1 |

As operações são atendidas por `core/rice_core/sandbox/mock.py`, com dados de `shared/fixtures/mock/scenarios.json`. Os jobs simulados usam um executor próprio e não iniciam os comandos reais.

Com `RICE_MOCK=1`, se o daemon simulado não estiver disponível, o CLI retorna código 3 com a mensagem `o modo simulado não está disponível; nenhuma operação real foi executada.`

O teste `test_mock_mode_does_not_change_real_state` executou desconexão de Wi-Fi, próxima faixa, alteração de perfil de energia, troca de workspace, backup e limpeza da área de transferência no modo simulado. O estado de energia real permaneceu igual e nenhum backup foi criado no diretório de backups do ambiente isolado.

Durante o desenvolvimento, antes da inclusão do executor simulado de jobs, uma execução anterior de `backup.create` no modo simulado criou backups dentro de `$XDG_STATE_HOME/rice/mock/xdg/state/rice/backups`, no diretório isolado `/tmp/rice-v02-8SN8`. Depois da correção, o job simulado responde `Operação simulada; nenhuma alteração real foi feita.`

## Comandos

```bash
rice dev mock
rice dev mock start
rice dev mock stop
rice dev mock status
rice dev mock scenarios
rice dev mock scenario network ethernet
rice dev mock emit media.track.changed
rice dev mock events
rice dev mock reset
```

`rice dev mock start` inicia o daemon simulado sem limite de inatividade.

Com `RICE_MOCK=1`, os comandos da v0.1 são enviados ao daemon simulado:

```bash
RICE_MOCK=1 rice network status --json
RICE_MOCK=1 rice media status --json
RICE_MOCK=1 rice state --json
```

## Cenários

| Domínio | Cenários |
|---|---|
| network | `wifi-connected`, `wifi-disconnected`, `ethernet`, `signal-change`, `dns-failure`, `high-latency` |
| media | `playing`, `paused`, `track-changed`, `disconnected` |
| system | `normal`, `battery-low`, `high-temperature` |
| desktop | `workspace-1`, `focus-changed` |
| services | `active`, `stopped`, `failed`, `restarting` |
| power | `balanced`, `battery-saver` |

As fixtures de mídia incluem capa em `shared/fixtures/mock/artwork.svg` e letras. As fixtures de sistema incluem CPU, GPU, memória, temperatura, bateria e armazenamento. As fixtures de desktop incluem workspaces, monitores e janelas. A rede inclui resultado de benchmark.

## Eventos simulados

```text
network.connected
network.disconnected
network.signal.changed
media.track.changed
media.playback.started
media.playback.paused
media.player.disappeared
battery.low
system.service.failed
window.focus.changed
workspace.changed
```

Emitir um evento também seleciona o cenário associado a ele.

```bash
rice dev mock emit network.connected
rice dev mock emit network.disconnected
rice dev mock emit media.track.changed
rice dev mock emit battery.low
rice dev mock emit system.service.failed
```

## Unidades systemd

`systemd/user/rice-daemon-mock.service` e `systemd/user/rice-daemon-mock.socket` estão no repositório e não foram habilitados.
