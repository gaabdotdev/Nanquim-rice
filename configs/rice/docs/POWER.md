# Gerenciamento de energia

## Estratégia

O gerenciador ativo é o `power-profiles-daemon` 0.30. TLP, tuned, auto-cpufreq e Powertop não estão instalados. O módulo `power` usa somente o power-profiles-daemon e não instala outro gerenciador.

## Comandos

```bash
rice power status
rice power profiles
rice power battery
rice power doctor
rice power suspend-status
rice power set balanced --dry-run
rice power set balanced
rice power set battery-saver
rice power set performance
rice power previous
```

| Perfil do RICE | Perfil do power-profiles-daemon |
|---|---|
| `battery-saver` | `power-saver` |
| `balanced` | `balanced` |
| `performance` | `performance` |

A alteração exige confirmação. O perfil anterior é registrado e pode ser restaurado com `rice power previous`.

O perfil ativo observado é `performance`. Ele não foi alterado.

## Estado desta máquina

- Computador de mesa, sem bateria. `rice power battery` informa que não há bateria.
- Não há dispositivo de retroiluminação.
- `sleep.target`, `suspend.target`, `hibernate.target` e `hybrid-sleep.target` estão mascarados.
- O logind informa que a suspensão não está disponível.
- `gaab-homelab` bloqueia suspensão, inatividade e ação da tampa, com o motivo “Homelab must stay online”.
- `/etc/systemd/logind.conf.d/99-gaab-homelab.conf` define as ações de tampa e de inatividade como `ignore`.

O RICE não altera essas políticas. A configuração do hypridle não suspende o computador.

## Eventos

O observador de eventos acompanha `ActiveProfile` do power-profiles-daemon e publica `power.profile.changed`. Eventos de bateria dependem do UPower e de uma bateria presente.

Referência: https://linrunner.de/tlp/ para o TLP, que não é usado nesta instalação, e a documentação do power-profiles-daemon.
