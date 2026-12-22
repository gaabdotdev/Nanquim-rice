# 04 — Auditoria dos serviços do sistema

Prioridade: P0.

Resultado: **PASS com limitações documentadas**. Áudio de saída, portais, Polkit e notificações estão funcionando. O bloqueio real da sessão não foi executado.

Os serviços foram verificados na sessão ativa. O mako foi disponibilizado no diretório do usuário para corrigir a ausência do daemon de notificações. Nenhum serviço do sistema foi habilitado ou desabilitado, e o banco de pacotes do Debian não foi alterado.

## Áudio

| Item | Estado |
|---|---|
| PipeWire | 1.4.2, serviço de usuário ativo e habilitado |
| pipewire-pulse | Ativo e habilitado |
| WirePlumber | Ativo e habilitado |
| PulseAudio | Serviço inativo; habilitado, sem processo em execução |
| Servidor informado | `PulseAudio (on PipeWire 1.4.2)` |
| D-Bus da sessão | Disponível |
| Saída padrão | `alsa_output.pci-0000_0c_00.6.analog-stereo`, Ryzen HD Audio Controller Estéreo analógico |
| Volume da saída | 0.30, sem mudo |
| Entrada padrão informada por `rice audio status` | `alsa_output.pci-0000_0c_00.6.analog-stereo.monitor` |
| Lista de fontes em `rice audio status` | Vazia |
| Perfil ativo da placa | `output:analog-stereo` |
| Perfil `input:stereo-fallback` | Indisponível |

Testes:

| Teste | Resultado |
|---|---|
| Reprodução de tom de 440 Hz com `pw-play` | O comando terminou com código 0. O volume permaneceu 0.30. |
| Arquivo do tom | PCM, 48 kHz, estéreo, duração 0,35 s, RMS 926,4 |
| Gravação do monitor da saída com `pw-record` | Arquivo PCM de 2,97 s, RMS 0,0 |
| Saída sonora confirmada pela gravação do monitor | NOT_TESTED: a gravação ficou silenciosa e não confirma que o tom chegou à saída |
| Microfone | NOT_AVAILABLE: não há fonte de captura ativa no perfil atual |

O perfil de áudio não foi alterado.

## XDG Portals

| Serviço | Estado |
|---|---|
| `xdg-desktop-portal.service` | Ativo, versão 1.20.3 |
| `xdg-desktop-portal-hyprland.service` | Ativo, versão 1.3.12 |
| `xdg-desktop-portal-gtk.service` | Ativo, versão 1.15.3 |

O nome `org.freedesktop.portal.Desktop` está registrado no D-Bus da sessão.

Interfaces observadas: ScreenCast versão 5, Screenshot versão 2 e FileChooser versão 4.

Configuração:

- `/usr/share/xdg-desktop-portal/hyprland-portals.conf`: `default=hyprland;gtk`.
- `rice services portals --json`: `user_config: null`.
- `~/.config/xdg-desktop-portal/driftwm-portals.conf` existe e define `default=gtk`, ScreenCast `wlr;cosmic` e Screenshot `wlr`. O nome do arquivo corresponde ao desktop DriftWM. A sessão atual informa `XDG_CURRENT_DESKTOP=Hyprland`.
- A configuração do repositório `modules/system-services/config/xdg-desktop-portal/hyprland-portals.conf` não está implantada.

| Teste | Resultado |
|---|---|
| Serviços e interfaces D-Bus | PASS |
| Captura da tela inteira com `grim` | PASS; PNG de 1920x1080 |
| Captura de tela pela interface do portal | NOT_TESTED |
| Compartilhamento de tela por aplicação | NOT_TESTED |
| Seletor de arquivos por aplicação | NOT_TESTED: abriria um diálogo interativo |

## Polkit

| Item | Estado |
|---|---|
| `polkit.service` | Ativo |
| Agente gráfico | `/usr/libexec/hyprpolkitagent`, PID 497233 |
| `hyprpolkitagent.service` | Ativo e habilitado |
| Agentes gráficos encontrados | 1 |

Não há agentes gráficos concorrentes.

A autenticação administrativa gráfica não foi solicitada. Resultado: NOT_TESTED. `sudo -n true` falhou porque exige senha.

## Notificações

### Estado inicial

| Item | Estado |
|---|---|
| Proprietário de `org.freedesktop.Notifications` | Nenhum |
| mako | Não instalado; pacote `mako-notifier`, candidato 1.10.0-1 |
| dunst | Não instalado |
| swaync | Não instalado |
| `notify-send` | Instalado |

O primeiro envio de teste terminou com código 1:

```text
GDBus.Error:org.freedesktop.DBus.Error.ServiceUnknown: The name org.freedesktop.Notifications was not provided by any .service files
```

`rice notifications status --json` terminou com código 3. `sudo -n true` informou que uma senha é necessária, então o pacote não foi instalado pelo gerenciador de pacotes.

### Correção

Antes da alteração, foi criado o snapshot `20261220-165301-905238-before-notification-fix-1fd23d`.

O pacote `mako-notifier_1.10.0-1_amd64.deb` foi baixado do repositório Debian com `apt-get download`. Seu SHA-256, `690ce199779e61252d59c7d62d8f27344e23f7eda67c0106ff7acaafae90e9b2`, confere com o valor publicado por `apt-cache show mako-notifier`. O pacote foi extraído em `~/.local/opt/mako-notifier/`. Todas as bibliotecas exigidas por `mako` e `makoctl` estavam disponíveis.

| Destino | Origem |
|---|---|
| `~/.local/bin/mako` | Link para `~/.local/opt/mako-notifier/usr/bin/mako` |
| `~/.local/bin/makoctl` | Link para `~/.local/opt/mako-notifier/usr/bin/makoctl` |
| `~/.config/mako/config` | Link para `modules/notifications/config/mako/config` |
| `~/.local/share/dbus-1/services/fr.emersion.mako.service` | Link para `modules/notifications/config/dbus-1/services/fr.emersion.mako.service` |

`rice install notifications --yes` implantou os dois arquivos de configuração e criou antes o snapshot `20261220-165351-401070-before-install-446c5c`.

O arquivo de ativação associa `org.freedesktop.Notifications` a `/home/gaab/.local/bin/mako`. O D-Bus da sessão passou a listar esse nome como ativável depois de `ReloadConfig`.

### Testes após a correção

| Teste | Resultado |
|---|---|
| `notify-send` com urgência normal | Código 0; o D-Bus iniciou `/home/gaab/.local/bin/mako`; `makoctl list` registrou a notificação |
| Urgências baixa e crítica | Código 0; `makoctl list` registrou `Urgency: low` e `Urgency: critical` |
| Exibição | A captura da tela mostrou `RICE visível captura` no canto superior direito |
| `rice notifications status --json` | Código 0; `daemon_registered: true` |
| Modo não perturbe | `rice notifications dnd enable` ativou o modo. A notificação enviada nesse modo foi registrada por `makoctl list` e não apareceu na captura da tela. `rice notifications dnd disable` voltou ao modo `default` |
| Reativação | O processo do mako foi encerrado com SIGTERM. O nome ficou sem proprietário. Um novo `notify-send` terminou com código 0 e o D-Bus iniciou outro processo do mako, que registrou a notificação |
| Duplicidade | Um processo `mako`; dunst e swaync ausentes |
| `rice doctor` | Daemon de notificações: OK, registrado por mako |

Resultado das notificações: **PASS**.

As notificações de teste foram dispensadas com `makoctl dismiss --all`. O modo não perturbe ficou desativado.

A ativação pelo D-Bus permite iniciar o daemon quando uma aplicação envia uma notificação, inclusive depois de novo login, enquanto o arquivo de ativação e os executáveis permanecerem nos caminhos configurados. O início automático após login não foi observado por reinício da sessão.

## Bloqueio e inatividade

| Item | Estado |
|---|---|
| hyprlock | Não instalado; candidato 0.9.6-1~bpo13+1 nos backports |
| swaylock | 1.8.2 instalado |
| Bloqueador selecionado por `modules/system-services/scripts/lock.sh` | swaylock |
| `rice lock --dry-run` | Código 0: `Dry-run: a sessão seria bloqueada.` |
| Atalho manual na configuração ativa | Ausente |
| Atalho no repositório | `CTRL + ALT + L`, executa `rice lock` |
| hypridle | 0.1.7 instalado; serviço inativo e desabilitado |
| `rice-hypridle.service` | Unidade não encontrada no diretório de usuário |
| Processos de bloqueio em execução | Nenhum |
| Suspensão | `suspend.target` mascarado |
| Inibidor | `gaab-homelab` bloqueia `sleep:idle:handle-lid-switch` |

O bloqueio e o desbloqueio reais não foram executados, porque bloqueariam a sessão em uso. Resultado: NOT_TESTED.

Suspensão e hibernação não foram executadas.

## Systemd

| Unidade | Estado |
|---|---|
| Serviços de usuário em execução | 25 |
| Serviços do sistema em execução | 36 |
| `ydotool.service`, usuário | failed |
| `me.proton.vpn.split_tunneling.service`, sistema | failed |
| `rice-events.service` | Inativo; unidade não instalada no diretório de usuário |

As duas unidades com falha não pertencem aos serviços essenciais auditados do RICE. Elas não foram alteradas.

O gerenciador de usuário terminou a inicialização em 1,515 s.

## Duplicidade

| Componente | Instâncias |
|---|---|
| Agente Polkit gráfico | 1 |
| Daemon de notificações | 1 processo `mako` |
| Servidor de áudio | PipeWire; PulseAudio inativo |
| Portal principal | 1 processo `xdg-desktop-portal`, com backends Hyprland e GTK |

## Dependência da camada visual

Áudio, portais, Polkit e notificações funcionam sem barra, launcher ou widgets.

Limitações restantes deste pilar:

- O bloqueio e o desbloqueio reais não foram testados.
- O microfone está indisponível no perfil de áudio ativo.
- A gravação do monitor da saída de áudio ficou silenciosa.
- Compartilhamento de tela, seletor de arquivos e autenticação gráfica do Polkit não foram testados interativamente.
