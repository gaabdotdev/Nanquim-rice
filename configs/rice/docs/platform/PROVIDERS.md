# Providers e adapters

O registro de providers fica em `core/rice_core/providers/registry.py`.

## Contrato

Cada provider informa domínio, nome, versão, tipo, capacidades, prioridade e health check. O health check informa disponibilidade, status, comandos ausentes, tecnologia, falhas e último erro.

## Providers do sistema

| Domínio | Provider | Verificação | Tecnologia |
|---|---|---|---|
| network | `networkmanager` | `nmcli` | NetworkManager via nmcli |
| media | `mpris` | `playerctl` | MPRIS via D-Bus e playerctl |
| media | `spotify-web-api` | configuração Spotify habilitada e com `client_id` | Spotify Web API opcional, prioridade 200 |
| desktop | `hyprland` | `hyprctl` | Hyprland IPC |
| system | `linux` | sempre disponível | /proc, /sys e ferramentas do sistema |
| power | `power-profiles-daemon` | `powerprofilesctl` | power-profiles-daemon |
| services | `systemd` | `systemctl` | systemd |
| terminal | `kitty` | `kitty` | Kitty e rice-terminal |
| audio | `pipewire` | `wpctl` | PipeWire e WirePlumber |
| devices | `bluez` | `bluetoothctl`, opcional | BlueZ |
| notifications | `mako` | `makoctl`, opcional | mako |
| clipboard | `wl-clipboard` | `wl-paste` | wl-clipboard |

O provider Spotify lê `enabled` e `client_id` em `$XDG_CONFIG_HOME/rice/media.local.yaml`, `modules/media/config/media.local.yaml` ou `modules/media/config/media.yaml`. Sem configuração habilitada, o status é `NOT_CONFIGURED`.

## Providers simulados

No modo simulado, cada domínio das fixtures recebe um provider `mock-<domínio>`.

## Seleção

Há um provider ativo por domínio. A seleção considera a prioridade e a disponibilidade. Um provider registrado com nome repetido no mesmo domínio é recusado com `CONFLICT`.

Quando o provider ativo muda ou fica indisponível, o registro publica `provider.available` ou `provider.unavailable`.

## Execução

Os providers descrevem disponibilidade e seleção. As operações continuam sendo executadas pelos handlers dos módulos da v0.1, que acessam NetworkManager, MPRIS, Hyprland, systemd e as demais ferramentas. A consulta de estado verifica a disponibilidade do provider do domínio antes de consultar a operação.

A indisponibilidade de um provider não impede os outros domínios.

## Consulta

```text
providers.list
providers.health
```

Os dois métodos retornam os domínios, o provider ativo, a disponibilidade e a descrição de cada provider.
