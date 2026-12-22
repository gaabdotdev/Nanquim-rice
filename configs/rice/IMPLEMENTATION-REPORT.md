# Relatório de implementação — RICE Core

Data: 20 de dezembro de 2026.

## 1. Resumo executivo

Estado inicial: o repositório continha o módulo de terminal baseado no Kitty, em `modules/terminal/`. Não havia CLI unificada, deployment, sistema de eventos nem os demais módulos operacionais. A sessão ativa usa Hyprland 0.55.2 com `~/.config/hypr/hyprland.lua` e módulos em `~/.config/hypr/modules/`.

Estado final: o repositório contém o RICE Core, o comando `rice`, 14 módulos descobertos por manifesto, configuração modular do Hyprland, deployment com backup e restauração, sistema de eventos, diagnóstico, testes e documentação.

O deployment não foi aplicado à configuração ativa. `rice install --dry-run` mostra conflito em `~/.config/hypr/hyprland.lua`, que é um arquivo existente do usuário. Os checksums da configuração ativa do Hyprland e do Kitty permaneceram iguais aos registrados na auditoria.

A última execução de `rice doctor` apresentou OK=70, WARNING=13, ERROR=0, NOT_AVAILABLE=14 e NOT_TESTED=2.

## 2. Arquitetura

Três camadas:

- Core, em `core/rice_core/`: CLI, descoberta de módulos, deployment, backup, diagnóstico, eventos, IPC do Hyprland, estado, logs e segurança.
- Módulos, em `modules/`: funcionalidades independentes registradas por `module.yaml`.
- Experiência: camada visual futura, não implementada.

O Core descobre os módulos lendo `modules/*/module.yaml`. Cada ponto de entrada registra seus próprios comandos.

As configurações-fonte ficam no repositório. Os dados de execução ficam nos diretórios XDG de estado, cache e runtime.

Detalhes em `docs/ARCHITECTURE.md`.

## 3. Módulos

| Módulo | Responsabilidade | Dependências principais |
|---|---|---|
| `terminal` | módulo Kitty existente, integrado por `rice terminal` | Kitty 0.41.1 |
| `hyprland` | configuração operacional e áreas de trabalho | Hyprland 0.55.2, hyprctl |
| `system-services` | D-Bus, Polkit, áudio, portais, bloqueio e inatividade | PipeWire, WirePlumber, portais, hyprpolkitagent, hypridle; hyprlock opcional |
| `network` | Wi-Fi, Ethernet, DNS, diagnósticos, benchmarks e histórico | NetworkManager, nmcli; iperf3, librespeed-cli, speedtest e wavemon opcionais |
| `media` | MPRIS, capas, letras e Spotify opcional | playerctl, D-Bus, Secret Service |
| `system-health` | CPU, GPU, memória, armazenamento, bateria e sensores | lm-sensors; smartmontools e nvme-cli opcionais |
| `power` | perfis de energia | power-profiles-daemon, UPower |
| `security` | auditoria somente leitura | ss, systemctl; nftables |
| `clipboard` | área de transferência e histórico | wl-clipboard; cliphist opcional |
| `screenshots` | capturas e gravação | grim, slurp; wl-clipboard e wf-recorder opcionais |
| `devices` | Bluetooth, USB e áudio | lsusb, bluetoothctl, wpctl |
| `notifications` | notificações e modo não perturbe | mako-notifier opcional, notify-send |
| `context-manager` | sete perfis operacionais | sessões do módulo de terminal |
| `application-defaults` | associações MIME e terminal padrão | xdg-utils |

Cada módulo tem `README.md`.

## 4. Configurações

Hyprland, em `modules/hyprland/config/`:

- `hyprland.lua`
- `environment/xdg.lua`, `environment/wayland.lua`, `environment/applications.lua`, `environment/session.lua`
- `monitors/detection.lua`, `monitors/profiles.lua`
- `input/keyboard.lua`, `input/mouse.lua`, `input/touchpad.lua`
- `workspaces/definitions.lua`, `workspaces/rules.lua`
- `keybindings/terminal.lua`, `keybindings/navigation.lua`, `keybindings/window-management.lua`, `keybindings/workspaces.lua`, `keybindings/media.lua`, `keybindings/hardware.lua`, `keybindings/utilities.lua`, `keybindings/reserved.lua`
- `window-rules/functionality.lua`, `window-rules/dialogs.lua`
- `autostart/services.lua`, `autostart/applications.lua`
- `programs/defaults.lua`
- `integrations/terminal.lua`, `integrations/services.lua`

Outras configurações:

- `modules/system-services/config/hypridle/hypridle.conf`
- `modules/system-services/config/hyprlock/hyprlock.conf`
- `modules/system-services/config/xdg-desktop-portal/hyprland-portals.conf`
- `systemd/user/rice-hypridle.service`
- `systemd/user/rice-events.service`
- `modules/clipboard/config/clipboard.yaml`
- `modules/screenshots/config/screenshots.yaml`
- `modules/media/config/media.yaml`
- `modules/notifications/config/mako/config`
- `modules/network/config/network.yaml`
- `modules/power/config/profiles.yaml`
- `modules/application-defaults/config/categories.yaml`
- `modules/context-manager/config/general.yaml`, `development.yaml`, `ai-lab.yaml`, `homelab.yaml`, `media.yaml`, `presentation.yaml`, `battery-saver.yaml`
- configurações do Kitty em `modules/terminal/kitty/`

A configuração do Hyprland do repositório foi aceita por `Hyprland --verify-config`, com resultado `config ok`. Ela não define decoração, sombras, blur, bordas, gaps ou animações.

## 5. CLI

Comandos centrais:

```text
rice
rice --help
rice --version
rice status
rice doctor [--json] [--module MÓDULO] [--verbose] [--only-problems] [--output ARQUIVO]
rice install [MÓDULO] [--dry-run] [--replace-conflicts] [--install-packages] [--with-terminal]
rice update [MÓDULO] [--dry-run]
rice backup [--list] [--label NOME]
rice restore [ID] [--module MÓDULO] [--dry-run] [--force]
rice modules [list|status]
rice config validate|deploy|diff|restore
rice deployment verify|status|uninstall
rice events [status|watch|follow] [--follow] [--name PREFIXO] [--duration SEGUNDOS]
rice logs [--follow] [--lines N]
rice lock
```

Comandos dos módulos:

```text
rice hyprland status|validate|binds|reload|windows
rice workspace list|switch|move|previous|monitors|scratchpad
rice terminal ...
rice services status|dbus|polkit|portals|audio|lock|idle
rice audio status|volume|mute|set-default
rice network status
rice network wifi status|scan|connect|disconnect|reconnect|forget|enable|disable|signal|profiles|monitor
rice network ethernet status|interfaces|diagnostics|profiles|set-static|set-dhcp|set-dns
rice network dns|routes|diagnose|ping|traceroute|public-ip
rice network benchmark [--lan --host HOST --reverse --udp]
rice network history|compare|report
rice media status|players|play|pause|play-pause|next|previous|stop|volume|seek|artwork|lyrics
rice media spotify status|login|logout|current|devices|control
rice health [cpu|gpu|memory|storage|battery|temperatures|report]
rice power status|profiles|set|battery|doctor|previous|suspend-status
rice security status|audit|firewall|ssh|services|permissions|ports
rice clipboard status|copy|paste|types|history|search|decode|clear|pause|resume|enable|disable|watch|selection
rice screenshots capture|full|region|clipboard|window|monitor|status|list
rice screenshots record start|stop|status
rice devices list|usb|audio
rice devices bluetooth status|devices|scan|pair|connect|disconnect|remove|info|trust|power
rice notifications status|dnd|clear|history|restore|start|send
rice context list|status|show|activate|previous
rice defaults status|list|get|set|candidates|terminal|history|restore
```

Opções globais: `--json`, `--yes`, `--dry-run`, `--verbose` e `--timeout`.

Códigos de saída: 0 sucesso, 1 erro, 2 uso inválido, 3 indisponível, 4 confirmação necessária, 5 conflito.

## 6. Integrações

- Hyprland 0.55.2: configuração Lua, socket de comando e socket de eventos.
- Kitty 0.41.1: módulo existente preservado. `rice terminal session ai-lab --print` encaminha os argumentos ao `rice-terminal`. O controle remoto usa sockets Unix em instâncias iniciadas explicitamente.
- NetworkManager 1.52.1: fonte de verdade da rede, consultada por `nmcli`.
- PipeWire 1.4.2 e WirePlumber: estado e controle de áudio por `wpctl`.
- MPRIS e playerctl: reprodução atual e controles. O player observado foi o Brave.
- LRCLIB: letras, somente quando solicitadas.
- Spotify Web API: integração opcional com OAuth e PKCE, desativada e sem Client ID.
- systemd: estado dos serviços e unidades de usuário do RICE.
- D-Bus: MPRIS, NetworkManager, UPower, power-profiles-daemon, systemd, notificações, sessão e Secret Service.
- Portais XDG: backends Hyprland e GTK configurados no repositório.
- Polkit: o agente existente `hyprpolkitagent` é mantido; a configuração não inicia outro agente.
- udev: eventos de dispositivos.

## 7. Segurança

- O deployment recusa origens fora do repositório e destinos fora dos diretórios do usuário.
- Conflitos não são sobrescritos sem autorização e backup.
- Alterações externas são preservadas na restauração.
- Senhas de Wi-Fi são solicitadas por `nmcli --ask`.
- Tokens do Spotify ficam no Secret Service.
- Logs e saídas ocultam credenciais reconhecidas.
- A auditoria de SSH não lê chaves privadas.
- Diretórios de estado e runtime do RICE têm permissão 0700; o socket e o arquivo de eventos têm permissão 0600.
- A auditoria de segurança é somente leitura.
- Uma busca por padrões de token e segredo no repositório não encontrou ocorrências.

Detalhes em `docs/SECURITY.md`.

## 8. Testes

Comando:

```bash
python3 -m unittest discover -s tests -t . -v
```

Resultado: 111 testes executados, todos aprovados, código de saída 0. Incluem testes unitários, de segurança e de integração somente leitura.

Verificações operacionais:

- Deployment em diretório temporário: conflito com código 5; instalação autorizada de 37 links; segunda instalação com 37 itens inalterados; detecção de alteração externa e link quebrado; restauração com preservação do arquivo alterado; restauração do `hyprland.lua` original; remoção dos diretórios vazios criados.
- Instalação por módulo em dry-run: `rice install network`, `health`, `power`, `security`, `devices`, `context-manager` e `application-defaults` terminaram com código 0. Antes da correção, esses comandos terminavam com código 1 e a mensagem “O plano contém erros”, porque os módulos não declaram arquivos de deployment.
- `rice install terminal --dry-run`: código 0 e 38 alterações previstas. O plano deixou de incluir `scripts/utilities/__pycache__/session-from-ls.cpython-313.pyc`. O instalador informou que os arquivos visuais do Kitty e a paleta não são instalados.
- Capturas de tela completa, de monitor e de janela geraram arquivos PNG.
- Gravação pelo RICE em caminho com espaços e acentos: MP4 H.264, 1920x1080, 287 quadros, duração de 3,8124 segundos, decodificado sem erro. O processo foi encerrado por `rice screenshots record stop`.
- Observador de eventos por 5 segundos: 6 eventos do Hyprland registrados, fontes D-Bus inscritas e udev ativo.

Correção da gravação: o wf-recorder 0.5.0 no modo padrão não encerrou após SIGINT e SIGTERM com a tela estática, e o arquivo ficou com duração 0. A gravação passou a usar `--no-damage`. O encerramento também verifica se o arquivo existe e tem duração válida.

Limitações: logout e login, suspensão e retomada, bloqueio real, pressionamento físico dos atalhos da nova configuração, seleção interativa de região, Wi-Fi, Bluetooth, benchmarks reais e login do Spotify não foram testados. A lista está em `docs/TESTING.md`.

## 9. Deployment

Prontos para instalação por link simbólico:

- `~/.local/bin/rice`
- configuração do Hyprland e seus 27 arquivos modulares em `~/.config/hypr/`
- configurações de clipboard, mídia e capturas em `~/.config/rice/`
- configuração do mako em `~/.config/mako/config`
- `hypridle.conf`, `hyprlock.conf` e configuração dos portais
- unidades `rice-hypridle.service` e `rice-events.service`

Aplicado na configuração ativa: o link do comando, instalado em 20 de dezembro de 2026 às 15:37 a pedido do usuário com `./rice install core`. `~/.local/bin/rice` aponta para `/home/gaab/Documentos/gitHub/RICE/rice`. `rice deployment verify` informa esse link como OK, e o manifesto registra somente essa entrada.

As configurações do Hyprland e dos demais módulos não foram aplicadas à configuração ativa.

Aguardando decisão:

- substituição de `~/.config/hypr/hyprland.lua`, que está em conflito;
- `SUPER + SHIFT + S`: a configuração ativa passou a usar esse atalho às 15:33 para capturar uma área com `/home/gaab/.config/hypr/scripts/screenshot-area.sh`. Em `modules/hyprland/config/keybindings/window-management.lua`, o mesmo atalho move a janela para o scratchpad `special:rice`. A aplicação da configuração do repositório substituiria o atalho de captura;
- instalação da configuração funcional do módulo de terminal, que não está instalada;
- habilitação das unidades de usuário;
- instalação de pacotes opcionais.

O módulo de terminal mantém instalador próprio, executado por `rice install terminal`.

Os módulos `network`, `system-health`, `power`, `security`, `devices`, `context-manager` e `application-defaults` não declaram arquivos de deployment. `rice install` e `rice update` para esses módulos informam que nenhum arquivo precisa ser instalado e listam as dependências ausentes. Se faltar uma dependência obrigatória, o código de saída é 3.

## 10. Pendências

- Não há interface Wi-Fi.
- Não há adaptador Bluetooth, e o serviço Bluetooth está inativo.
- Não há bateria nem retroiluminação.
- Nenhum daemon de notificações está registrado, e o mako não está instalado.
- `hyprlock` não está instalado; o bloqueio usa `swaylock`.
- `iperf3`, `librespeed-cli`, `speedtest`, `wavemon`, `smartmontools` e `nvme-cli` não estão instalados.
- A suspensão está mascarada e bloqueada pelo inibidor do homelab.
- A Spotify Web API não está autorizada.
- A consulta de letras da faixa observada não encontrou resultado.
- O observador de eventos não está em execução contínua.
- O banco do cliphist tem modo 0644, dentro de diretório 0700.
- Há um observador externo da área de transferência.
- Nenhum serviço de firewall está ativo.
- `me.proton.vpn.split_tunneling.service` e `ydotool.service` estão em falha.
- Nenhuma licença foi definida.
- O diretório `RICE/` tem um repositório Git próprio, com o commit `c36de78` (“Firt commit”), de 20 de dezembro de 2026 às 15:26. No repositório Git de `/home/gaab/Documentos/gitHub`, `RICE/` continua sem rastreamento. Depois desse commit, há alterações ainda não incluídas em commit, incluindo este relatório. Nenhum commit novo foi criado por esta implementação.

## 11. Como utilizar

```bash
cd ~/Documentos/gitHub/RICE

./rice doctor
./rice status
./rice modules status

./rice install --dry-run
./rice config diff
./rice config validate
./rice deployment verify

./rice workspace list
./rice hyprland validate

./rice network status
./rice network ethernet status
./rice network diagnose

./rice media status --json
./rice media players
./rice media lyrics --json

./rice health report
./rice power status
./rice security audit

./rice clipboard status
./rice screenshots full --output "/tmp/captura de teste.png"
./rice screenshots record start
./rice screenshots record stop

./rice devices list
./rice notifications status
./rice context list
./rice context activate development
./rice defaults status

./rice terminal status
./rice terminal session ai-lab --print

./rice events watch --duration 10
./rice events --limit 20
```

## 12. Próximas etapas

Antes da camada visual:

1. Revisar o plano de instalação e decidir sobre o conflito em `~/.config/hypr/hyprland.lua`.
2. Aplicar o deployment escolhido, recarregar o Hyprland e testar os atalhos.
3. Decidir sobre mako, hyprlock e as ferramentas opcionais.
4. Decidir se o observador de eventos deve ficar ativo pelo serviço de usuário.

A camada visual poderá usar as saídas JSON dos comandos e os eventos gravados em `$XDG_STATE_HOME/rice/events/events.jsonl` ou distribuídos pelo socket `$XDG_RUNTIME_DIR/rice/events.sock`. Os atalhos `SUPER + R`, `SUPER + SPACE` e `SUPER + SHIFT + SPACE` continuam reservados para launcher, paleta de comandos e painéis.
