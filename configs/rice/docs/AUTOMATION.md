# Automação e eventos

## Comando unificado

O executável `rice` encaminha cada comando ao Core ou ao módulo descoberto pelo manifesto.

```bash
./rice --help
./rice status
./rice doctor --json
./rice modules list
./rice logs
./rice logs --follow
```

Opções globais, aceitas em qualquer posição: `--json`, `--yes`, `--dry-run`, `--verbose` e `--timeout SEGUNDOS`.

## Eventos

```bash
rice events status
rice events
rice events --name media.
rice events --follow
rice events watch
rice events watch --duration 30
```

`rice events watch` inicia os adaptadores e permanece ativo até ser interrompido ou até o fim de `--duration`. A unidade `systemd/user/rice-events.service` executa o mesmo comando e não é habilitada automaticamente.

### Fontes

| Fonte | Mecanismo |
|---|---|
| Hyprland | socket de eventos `.socket2.sock`, com reconexão |
| MPRIS | D-Bus, `NameOwnerChanged` e `PropertiesChanged` |
| NetworkManager | D-Bus, `StateChanged` e `PropertiesChanged` |
| UPower | D-Bus, `PropertiesChanged` |
| power-profiles-daemon | D-Bus, `PropertiesChanged` de `ActiveProfile` |
| systemd | D-Bus, `PropertiesChanged` das unidades |
| Notificações | monitoramento das chamadas `Notify` |
| Sessão | `org.freedesktop.ScreenSaver.ActiveChanged` |
| Dispositivos | udev |
| Contexto | publicado por `rice context activate` |

### Nomes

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

Cada evento contém `id`, `name`, `source`, `timestamp` e `payload`.

### Formato de distribuição

- Arquivo: `$XDG_STATE_HOME/rice/events/events.jsonl`.
- Socket: `$XDG_RUNTIME_DIR/rice/events.sock`, permissão 0600, uma linha JSON por evento.

Em uma execução de 5 segundos, o observador conectou ao Hyprland, inscreveu as fontes D-Bus, ativou o udev e registrou 6 eventos: um `window.opened` e cinco `window.focus.changed`.

## Contextos

```bash
rice context list
rice context status
rice context show development
rice context activate development
rice context activate development --open-session
rice context activate presentation --apply-settings
rice context previous
```

Perfis: `general`, `development`, `ai-lab`, `homelab`, `media`, `presentation` e `battery-saver`.

A ativação registra o perfil atual e o anterior. Sessões do Kitty só são abertas com `--open-session`. O modo não perturbe e o perfil de energia só são aplicados com `--apply-settings`; a mudança de energia exige confirmação. Nenhum aplicativo é encerrado.

## Terminal

```bash
rice terminal status
rice terminal session list
rice terminal session ai-lab --print
rice terminal quick-access status
rice terminal remote status
rice terminal panel list
```

Os comandos são encaminhados a `modules/terminal/bin/rice-terminal`.

## Áreas de trabalho

```bash
rice workspace list
rice workspace switch 3
rice workspace move 3
rice workspace previous
rice workspace monitors
rice workspace scratchpad
```
