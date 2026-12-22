# Relatório de auditoria

Auditoria do sistema e do repositório RICE realizada em 20 de dezembro de 2026, antes e durante a construção do RICE Core. Os valores abaixo foram obtidos por comandos executados nesta máquina.

## Estado inicial do sistema

| Item | Valor observado |
|---|---|
| Distribuição | Debian GNU/Linux 13 (trixie), `DEBIAN_VERSION_FULL=13.5` |
| Kernel | 6.12.88+deb13-amd64 |
| Hyprland | 0.55.2, pacote `0.55.2+ds-1~bpo13+1`, provedor de configuração Lua |
| Kitty | 0.41.1, pacote `0.41.1-2+deb13u1` |
| Shell de login | `/usr/bin/fish`; `SHELL=/usr/bin/fish` |
| Shell das sessões de comando do agente | zsh |
| Python | 3.13.5, com PyYAML, python3-dbus, python3-gi e secretstorage |
| Sessão | Wayland, `XDG_CURRENT_DESKTOP=Hyprland` |
| CPU | AMD Ryzen 5 5500, 6 núcleos, 12 threads |
| Memória | 31 GiB de RAM; swap de 11 GiB |
| GPU | AMD Navi 33, Radeon RX 7600, driver `amdgpu` |
| Monitor | HDMI-A-1, LG Electronics LG FULL HD, 1920x1080 a 74,973 Hz, escala 1,00, posição 0x0 |
| Teclado | SEMICO USB Gaming Keyboard; layout `br`, variante `abnt2` |
| Mouse | Logitech G502 HERO |
| Touchpad | nenhum dispositivo de toque listado pelo Hyprland |
| Rede | NetworkManager 1.52.1 ativo; Ethernet `enp8s0` conectada a 1000 Mb/s, duplex completo, DHCP |
| Wi-Fi | nenhuma interface Wi-Fi presente |
| Outras interfaces | `tailscale0`, `docker0`, pontes Docker e interfaces `veth` |
| Serviços de rede adicionais | `iwd.service`, `wpa_supplicant.service` e `networking.service` ativos |
| Bluetooth | `bluez` 5.82 instalado; `bluetooth.service` habilitado e inativo; `/sys/class/bluetooth` sem adaptador |
| Áudio | PipeWire 1.4.2, `pipewire-pulse` e WirePlumber ativos; `pulseaudio.service` inativo |
| Saída de áudio padrão | Ryzen HD Audio Controller Estéreo analógico |
| Armazenamento | `/dev/sda`, EGON T2 240G, SATA; raiz com cerca de 80% de uso; swap em `sda3`; nenhum NVMe |
| Bateria | nenhuma fonte de alimentação em `/sys/class/power_supply` |
| Retroiluminação | nenhum dispositivo em `/sys/class/backlight` |
| Sensores | `lm-sensors` disponível: k10temp, acpitz e amdgpu |

## Serviços e componentes da sessão

- Polkit: `/usr/libexec/hyprpolkitagent`, um único processo, PID 497233; `hyprpolkitagent.service` de usuário ativo.
- Portais: `xdg-desktop-portal`, `xdg-desktop-portal-hyprland` e `xdg-desktop-portal-gtk` ativos.
- Secret Service: `org.freedesktop.secrets`, fornecido pelo `gnome-keyring-daemon`.
- Energia: `power-profiles-daemon` 0.30 ativo, perfil `performance`. Perfis disponíveis: `performance`, `balanced` e `power-saver`. TLP, tuned, auto-cpufreq e Powertop não estão instalados.
- Suspensão: `sleep.target`, `suspend.target`, `hibernate.target` e `hybrid-sleep.target` mascarados. `gaab-homelab` bloqueia `sleep:idle:handle-lid-switch` com o motivo “Homelab must stay online”. `/etc/systemd/logind.conf.d/99-gaab-homelab.conf` define as ações de tampa e inatividade como `ignore`.
- Inatividade: `hypridle` 0.1.7 instalado, serviço inativo.
- Bloqueio: `hyprlock` não instalado; candidato disponível em trixie-backports. `swaylock` 1.8.2 instalado.
- Notificações: nenhum processo possui `org.freedesktop.Notifications`. `mako-notifier` e `dunst` não estão instalados. `notify-send` está instalado.
- Área de transferência: `wl-clipboard` e `cliphist` 0.5.0 instalados. O banco `~/.cache/cliphist/db` tem modo 0644 e cerca de 61 MB; o diretório tem modo 0700. Há um observador externo, PID 3616: `wl-paste --type text --watch ...`.
- Capturas: `grim` 1.4.0, `slurp` 1.5.0 e `wf-recorder` 0.5.0 instalados.
- Mídia: `playerctl` 2.4.1 instalado.
- SSH: `ssh.service` ativo e habilitado.
- Firewall: pacote `nftables` instalado, serviço inativo. UFW e firewalld não estão instalados. As regras do nftables não podem ser lidas sem root.
- Serviços com falha: `me.proton.vpn.split_tunneling.service` e `ydotool.service` de usuário.

## Aplicativos padrão

| Categoria | Associação |
|---|---|
| Navegador e URLs HTTP/HTTPS | `brave-browser.desktop` |
| Editor de texto | `org.gnome.TextEditor.desktop` |
| PDF | `brave-browser.desktop` |
| Imagens | `org.gnome.Loupe.desktop` |
| Vídeo | `org.gnome.Totem.desktop` |
| Diretórios | `org.gnome.Nautilus.desktop` |
| Terminal | `kitty.desktop` em `~/.config/xdg-terminals.list` |

## Pacotes relevantes

Instalados: hyprland, kitty, hypridle, swaylock, grim, slurp, wl-clipboard, wf-recorder, cliphist, playerctl, lm-sensors, network-manager, power-profiles-daemon, xdg-desktop-portal-hyprland, hyprpolkitagent, bluez, brightnessctl, nftables.

Ausentes: hyprlock, mako-notifier, dunst, iperf3, librespeed-cli, speedtest, wavemon, smartmontools, nvme-cli, libsecret-tools.

## Estado inicial do repositório

O diretório `RICE/` não está rastreado pelo Git. O repositório Git fica em `/home/gaab/Documentos/gitHub`.

Componentes existentes antes do RICE Core:

- `modules/terminal/`: módulo do Kitty com instalador `install.sh`, desinstalador `uninstall.sh`, dispatcher `bin/rice-terminal`, configuração funcional em `kitty/rice/`, sessões `general`, `development`, `homelab` e `ai-lab`, perfil de controle remoto por socket Unix, painéis, scripts de automação e documentação própria. Esse módulo foi preservado e integrado ao comando `rice terminal`.
- A configuração ativa do Hyprland está em `~/.config/hypr/hyprland.lua` e carrega `modules/environment.lua`, `modules/monitor.lua`, `modules/input.lua`, `modules/keybinds.lua` e `modules/autostart.lua`.
- A configuração ativa do Kitty está em `~/.config/kitty/kitty.conf`, que inclui `theme.conf`.

Não havia CLI unificada, sistema de deployment, sistema de eventos nem os demais módulos operacionais.

## Configuração ativa preservada

Checksums SHA-256 conferidos ao final do trabalho:

| Arquivo | SHA-256 |
|---|---|
| `~/.config/hypr/hyprland.lua` | `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385` |
| `~/.config/hypr/modules/autostart.lua` | `51b58df292e0c3b6e72dedebb10755264173dc2048c27971500c7dfb5cc31f20` |
| `~/.config/hypr/modules/environment.lua` | `a0308007d1924553326c72aa494fb305542a9db2606c2ea93466312afdbe62b2` |
| `~/.config/hypr/modules/input.lua` | `f17d5beaa14bc88122263b45a7878e211fe962d5055f07386a71d3a25015d025` |
| `~/.config/hypr/modules/keybinds.lua` | `b93128574af6cec1e395f3caf4de8c9c8561e252c033416f679ce652a2f9a6c4` |
| `~/.config/hypr/modules/monitor.lua` | `2f82553423747f7aef393cb9459c88e84f460107e5a4c102336bb81a9bc70ef2` |
| `~/.config/kitty/kitty.conf` | `d1e3e11e0cb05ff7e55a43d0f8de751eb9f4967624fde9981e672aeaf7b22792` |
| `~/.config/kitty/theme.conf` | `59afb485f3f7ba20493d4236d872d053e0a4423b70c896a35956bae811ade3c9` |

A configuração do repositório preserva comportamentos da configuração ativa: layout `br/abnt2`, monitor com modo preferido, posição automática e escala 1, VRR, `SUPER + E` para o Nautilus, navegação pelas setas, `SUPER + W`, `SUPER + SHIFT + F`, `SUPER + SHIFT + M` e `SUPER + SHIFT + R`.

## Problemas encontrados

1. A configuração ativa do Hyprland é um arquivo regular do usuário. O deployment a identifica como conflito e não a substitui sem `--replace-conflicts --yes`.
2. Não há daemon de notificações registrado.
3. `hyprlock` não está instalado; o bloqueio usa `swaylock`.
4. A suspensão está mascarada e bloqueada pelo inibidor do homelab.
5. Não há interface Wi-Fi, adaptador Bluetooth, bateria nem retroiluminação.
6. As ferramentas opcionais de benchmark, monitoramento Wi-Fi e SMART não estão instaladas.
7. O banco do cliphist tem permissão 0644. O diretório que o contém tem permissão 0700, o que impede o acesso de outros usuários.
8. Existe um observador de área de transferência que não foi iniciado pelo RICE e não obedece à pausa do RICE.
9. O wf-recorder 0.5.0, no modo padrão baseado em alterações da tela, não encerrou após SIGINT e SIGTERM durante o teste com a tela estática. O arquivo resultante tinha um quadro e duração 0. A gravação do RICE passou a usar `--no-damage`, e o encerramento foi validado.
10. Dois serviços estão em estado de falha: `me.proton.vpn.split_tunneling.service` e `ydotool.service`.
11. Nenhum serviço de firewall está ativo. Há portas escutando em todas as interfaces, incluindo TCP 22, 3000, 3306, 5432 e 6379.

## Riscos de compatibilidade

- O Hyprland 0.55.2 usa configuração Lua. Arquivos no formato `hyprland.conf` não são carregados enquanto `hyprland.lua` existir.
- A substituição de `~/.config/hypr/hyprland.lua` muda os atalhos da sessão após `hyprctl reload`. O reload não foi executado.
- O instalador do módulo de terminal pode acrescentar a configuração funcional ao Kitty. Ele só é executado por `rice install terminal` ou com confirmação durante a instalação geral.
- O `bluetoothctl` pode ficar sem resposta quando o serviço Bluetooth está inativo. O módulo não o chama nesse estado.
- `iwd` está ativo junto com o NetworkManager. Nenhuma alteração foi feita nesses serviços.

## Recomendações

- Revisar `rice install --dry-run` e `rice config diff` antes de aplicar o deployment na configuração ativa.
- Instalar `mako-notifier` se o recebimento de notificações for necessário.
- Instalar `hyprlock` se o bloqueio preferencial for desejado.
- Instalar `iperf3`, `librespeed-cli`, `wavemon` e `smartmontools` somente se os recursos correspondentes forem usados.
- Avaliar o firewall e as portas expostas. O RICE apenas apresenta recomendações.
- Revisar a permissão do banco do cliphist.
- Decidir se o observador externo de área de transferência deve continuar.
- Definir uma licença para o repositório. Nenhuma licença foi especificada.
