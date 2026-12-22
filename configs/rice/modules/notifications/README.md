# Módulo notifications

Notificações da sessão Wayland pelo mako.

O pacote Debian é `mako-notifier`. O comando `rice install notifications` não instala pacotes do sistema.

Na auditoria pré-visual, o pacote `mako-notifier` 1.10.0-1 foi obtido do repositório Debian e extraído em `~/.local/opt/mako-notifier`. O SHA-256 do pacote é `690ce199779e61252d59c7d62d8f27344e23f7eda67c0106ff7acaafae90e9b2`. Os links `~/.local/bin/mako` e `~/.local/bin/makoctl` apontam para os executáveis dessa extração.

O arquivo `config/dbus-1/services/fr.emersion.mako.service` é instalado em `~/.local/share/dbus-1/services/fr.emersion.mako.service`. Ele associa `org.freedesktop.Notifications` a `/home/gaab/.local/bin/mako`, de modo que o D-Bus inicia o daemon quando uma notificação é enviada. O caminho do executável corresponde ao diretório pessoal desta instalação.

```bash
rice notifications status
rice notifications start
rice notifications dnd status
rice notifications dnd enable
rice notifications dnd disable
rice notifications dnd toggle
rice notifications clear
rice notifications history
rice notifications restore
rice notifications send "Título" "Mensagem"
```

`config/mako/config` define tempo de exibição, limite de notificações visíveis, agrupamento e o modo `do-not-disturb`. Não define cores, fontes ou bordas.

`scripts/start-daemon.sh` inicia o mako somente se ele estiver instalado e nenhum daemon estiver registrado no D-Bus. Ele é chamado na inicialização do Hyprland pela configuração do repositório.

Sem daemon em execução, os comandos que dependem dele terminam com código 3.
