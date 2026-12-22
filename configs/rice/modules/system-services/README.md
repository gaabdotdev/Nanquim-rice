# Módulo system-services

Serviços da sessão: D-Bus, polkit, áudio, portais XDG, bloqueio e inatividade.

## Configurações

| Arquivo | Destino |
|---|---|
| `config/hypridle/hypridle.conf` | `~/.config/hypr/hypridle.conf` |
| `config/hyprlock/hyprlock.conf` | `~/.config/hypr/hyprlock.conf` |
| `config/xdg-desktop-portal/hyprland-portals.conf` | `~/.config/xdg-desktop-portal/hyprland-portals.conf` |
| `systemd/user/rice-hypridle.service` | `~/.config/systemd/user/rice-hypridle.service` |
| `systemd/user/rice-events.service` | `~/.config/systemd/user/rice-events.service` |

Os serviços de usuário não são habilitados automaticamente.

## Comportamento

- O agente de polkit em uso é o `hyprpolkitagent`, iniciado pelo serviço de usuário. A configuração não inicia outro agente.
- O áudio usa PipeWire, pipewire-pulse e WirePlumber.
- O portal do Hyprland atende captura e compartilhamento de tela. O portal GTK fornece o seletor de arquivos. O seletor não é um gerenciador de arquivos.
- `scripts/lock.sh` usa hyprlock quando instalado e swaylock como alternativa. Não inicia uma segunda instância.
- O hypridle bloqueia a sessão antes da suspensão. Não há suspensão nem desligamento de tela por inatividade, porque este computador é de mesa e mantém a suspensão bloqueada para o homelab.

## Comandos

```bash
rice services status
rice services dbus
rice services polkit
rice services portals
rice services audio
rice services lock
rice services idle
rice audio status
rice audio volume
rice audio mute
rice lock
```

## Instalação e remoção

```bash
rice install system-services --dry-run
rice deployment uninstall system-services --dry-run
```

O pacote `hyprlock` está disponível em trixie-backports e não é instalado automaticamente.
