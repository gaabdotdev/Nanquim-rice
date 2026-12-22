# State Engine

O State Engine mantém snapshots em memória. O arquivo é `core/rice_core/state/engine.py`.

## Categorias

| Categoria | Operação consultada | Fonte | TTL |
|---|---|---|---|
| `system` | `status` | rice-core | 10 s |
| `hardware` | `health` | system-health | 15 s |
| `network` | `network.status` | NetworkManager | 5 s |
| `media` | `media.status` | MPRIS | 2 s |
| `desktop` | `workspace.list` | Hyprland IPC | 2 s |
| `terminal` | `terminal` com `status` | rice-terminal | 30 s |
| `power` | `power.status` | power-profiles-daemon/UPower | 15 s |
| `services` | `services.status` | systemd | 15 s |
| `security` | `security.status` | security | 60 s |
| `context` | `context.status` | context-manager | 10 s |

Os dados são consultados quando um cliente pede o snapshot e o cache expirou ou foi invalidado. O State Engine não executa consultas periódicas em segundo plano.

## Snapshot

```json
{
  "category": "network",
  "data": {},
  "source": "NetworkManager",
  "timestamp": "2026-12-20T23:00:00+00:00",
  "available": true,
  "age_seconds": 0.4,
  "ttl_seconds": 5.0,
  "refresh_state": "updated",
  "stale": false,
  "invalidated_by": null,
  "exit_code": 0,
  "message": null,
  "mode": "system"
}
```

`refresh_state` pode ser `cached`, `empty`, `updated`, `unavailable` ou `failed`.

`stale` é verdadeiro quando a idade supera o TTL, quando um evento invalidou a categoria ou quando a fonte está indisponível. Se uma atualização falhar e houver dado anterior, o último dado é mantido com `available: false` e `stale: true`.

No modo simulado, `mode` é `mock`.

## Atualização por eventos

Eventos invalidam categorias relacionadas:

| Prefixo | Categorias |
|---|---|
| `network.` | network |
| `media.` | media |
| `workspace.`, `window.`, `monitor.` | desktop |
| `battery.` | hardware, power |
| `power.` | power |
| `system.service.`, `session.` | services |
| `context.` | context |
| `terminal.` | terminal |

A próxima consulta de uma categoria invalidada consulta a fonte novamente.

No daemon do sistema, a consulta verifica o provider selecionado para `network`, `media`, `desktop`, `power`, `services` e `terminal`. Se não houver provider disponível, o snapshot informa indisponibilidade.

## Métodos e comandos

```text
state.get
state.get_system
state.get_network
state.get_media
state.get_desktop
state.get_hardware
state.get_terminal
state.get_power
state.get_services
state.get_security
state.get_context
```

`state.get` aceita `category`, `categories`, `refresh` e `max_age`.

```bash
rice state --json
rice state network --json
rice state media --refresh --json
```

O estado transitório permanece em memória e não é gravado no SQLite.
