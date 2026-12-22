# Configuração

Todos os arquivos de configuração mantidos pelo RICE estão no repositório. Os destinos em `~/.config` recebem links simbólicos criados pelo deployment.

A configuração ativa em `~/.config/hypr/hyprland.lua` é externa ao deployment do RICE e é preservada enquanto houver conflito. O inventário de `rice deployment verify` identifica esse conflito e lista também os arquivos gerenciados pelo módulo de terminal.

`rice backup` cria um snapshot das configurações do ambiente em `~/.local/state/rice/backups/`, com manifesto, `SHA256SUMS` e relatório. `rice backup --verify ID` confere a integridade. `rice restore ID --yes` restaura um snapshot depois dessa verificação. O procedimento de recuperação está em `docs/qa/pre-visual/06-recovery-audit.md`.

## Hyprland

O Hyprland 0.55.2 carrega `hyprland.lua`. O arquivo principal `modules/hyprland/config/hyprland.lua` importa:

| Responsabilidade | Arquivos |
|---|---|
| Ambiente | `environment/xdg.lua`, `environment/wayland.lua`, `environment/applications.lua`, `environment/session.lua` |
| Monitores | `monitors/detection.lua`, `monitors/profiles.lua` |
| Entrada | `input/keyboard.lua`, `input/mouse.lua`, `input/touchpad.lua` |
| Áreas de trabalho | `workspaces/definitions.lua`, `workspaces/rules.lua` |
| Atalhos | `keybindings/terminal.lua`, `navigation.lua`, `window-management.lua`, `workspaces.lua`, `media.lua`, `hardware.lua`, `utilities.lua`, `reserved.lua` |
| Regras de janelas | `window-rules/functionality.lua`, `window-rules/dialogs.lua` |
| Inicialização | `autostart/services.lua`, `autostart/applications.lua` |
| Programas | `programs/defaults.lua` |
| Integrações | `integrations/terminal.lua`, `integrations/services.lua` |

Destino instalado: `~/.config/hypr/`, com os mesmos subdiretórios.

Validação:

```bash
./rice hyprland validate
Hyprland --verify-config -c modules/hyprland/config/hyprland.lua
```

### Atalhos

| Atalho | Função |
|---|---|
| SUPER + Enter | abrir Kitty |
| SUPER + Q | fechar janela |
| SUPER + F | tela cheia |
| SUPER + V | janela flutuante |
| SUPER + H/J/K/L | mover o foco |
| SUPER + SHIFT + H/J/K/L | mover a janela |
| SUPER + 1...9 | ir para a área de trabalho |
| SUPER + SHIFT + 1...9 | mover a janela para a área de trabalho |
| SUPER + TAB | área de trabalho anterior |
| SUPER + SHIFT + TAB | área existente anterior |
| SUPER + CTRL + TAB | próxima área existente |
| SUPER + CTRL + H/L | foco no monitor à esquerda ou à direita |
| SUPER + CTRL + SHIFT + H/L | mover a janela para outro monitor |
| SUPER + ALT + H/J/K/L | redimensionar |
| SUPER + ALT + T | alternar a divisão do layout |
| SUPER + S | alternar o scratchpad `special:rice` |
| SUPER + SHIFT + S | mover a janela para o scratchpad |
| SUPER + M | abrir a confirmação de saída; Enter confirma, Escape cancela |
| SUPER + SHIFT + M | sair imediatamente, atalho existente preservado |
| SUPER + SHIFT + R | recarregar a configuração |
| SUPER + E | abrir o Nautilus, atalho existente preservado |
| PRINT | capturar região |
| SHIFT + PRINT | capturar a tela |
| CTRL + PRINT | capturar região para a área de transferência |
| ALT + PRINT | capturar a janela ativa |
| CTRL + ALT + L | bloquear a sessão |
| Teclas XF86 de volume, mudo e mídia | volume e reprodução |
| SUPER + ALT + seta para cima/baixo | volume |
| SUPER + ALT + M | mudo |
| SUPER + ALT + P/N/B | reproduzir ou pausar, próxima faixa, faixa anterior |
| XF86MonBrightnessUp/Down | brilho com brightnessctl; esta máquina não tem retroiluminação |

`SUPER + R`, `SUPER + SPACE` e `SUPER + SHIFT + SPACE` estão reservados em `keybindings/reserved.lua` e não têm atribuição.

As regras de janelas tratam diálogos modais, diálogos de arquivos, diálogos de autenticação, picture-in-picture e o ajuste de arraste de janelas XWayland. Nenhuma opção de decoração, sombra, blur, borda, gap ou animação é definida.

## Serviços da sessão

| Arquivo | Destino |
|---|---|
| `modules/system-services/config/hypridle/hypridle.conf` | `~/.config/hypr/hypridle.conf` |
| `modules/system-services/config/hyprlock/hyprlock.conf` | `~/.config/hypr/hyprlock.conf` |
| `modules/system-services/config/xdg-desktop-portal/hyprland-portals.conf` | `~/.config/xdg-desktop-portal/hyprland-portals.conf` |
| `systemd/user/rice-hypridle.service` | `~/.config/systemd/user/rice-hypridle.service` |
| `systemd/user/rice-events.service` | `~/.config/systemd/user/rice-events.service` |

O hypridle não suspende o computador e não desliga a tela por inatividade, porque a suspensão está mascarada e o homelab bloqueia suspensão e inatividade. O bloqueio por inatividade está comentado.

Os portais usam o backend do Hyprland para captura e compartilhamento de tela e o backend GTK para o diálogo de seleção de arquivos.

## Outras configurações

| Arquivo | Destino | Conteúdo |
|---|---|---|
| `modules/clipboard/config/clipboard.yaml` | `~/.config/rice/clipboard.yaml` | histórico, limite de itens, imagens e prévia |
| `modules/screenshots/config/screenshots.yaml` | `~/.config/rice/screenshots.yaml` | diretórios, nomes e formato |
| `modules/media/config/media.yaml` | `~/.config/rice/media.yaml` | player, capas, letras e Spotify |
| `modules/notifications/config/mako/config` | `~/.config/mako/config` | tempo, quantidade visível e modo não perturbe |
| `modules/network/config/network.yaml` | usado diretamente pelo módulo | diagnóstico e benchmarks |
| `modules/power/config/profiles.yaml` | usado diretamente pelo módulo | correspondência dos perfis |
| `modules/application-defaults/config/categories.yaml` | usado diretamente pelo módulo | categorias MIME |
| `modules/context-manager/config/*.yaml` | usado diretamente pelo módulo | sete perfis operacionais |

O módulo de terminal mantém suas configurações em `modules/terminal/kitty/`. A configuração funcional fica em `modules/terminal/kitty/rice/`.

## Validação

```bash
./rice config validate
```

O comando verifica os manifestos, os arquivos YAML e a configuração do Hyprland.
