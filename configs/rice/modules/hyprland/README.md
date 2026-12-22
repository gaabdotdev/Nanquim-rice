# Módulo Hyprland

Configuração operacional do Hyprland 0.55.2 e controle das áreas de trabalho nativas.

A versão instalada carrega `hyprland.lua`. Por isso os arquivos deste módulo usam Lua, com a mesma separação por responsabilidade prevista para a organização em `.conf`.

## Configuração

O arquivo principal é `config/hyprland.lua`. Ele importa:

| Responsabilidade | Arquivos |
|---|---|
| Ambiente | `config/environment/xdg.lua`, `wayland.lua`, `applications.lua`, `session.lua` |
| Monitores | `config/monitors/detection.lua`, `profiles.lua` |
| Entrada | `config/input/keyboard.lua`, `mouse.lua`, `touchpad.lua` |
| Áreas de trabalho | `config/workspaces/definitions.lua`, `rules.lua` |
| Atalhos | `config/keybindings/terminal.lua`, `navigation.lua`, `window-management.lua`, `workspaces.lua`, `media.lua`, `hardware.lua`, `utilities.lua`, `reserved.lua` |
| Regras de janelas | `config/window-rules/functionality.lua`, `dialogs.lua` |
| Inicialização | `config/autostart/services.lua`, `applications.lua` |
| Programas | `config/programs/defaults.lua` |
| Integrações | `config/integrations/terminal.lua`, `services.lua` |

A detecção de monitores usa `mode = "preferred"`, posição automática e escala 1.0. Nenhuma resolução é fixada. O teclado usa o layout `br`, variante `abnt2`, igual à configuração ativa encontrada na auditoria.

Não há opções de decoração, sombras, blur, bordas, gaps ou animações.

## Atalhos

| Atalho | Função |
|---|---|
| `SUPER + Return` | Abre o Kitty |
| `SUPER + E` | Abre o Nautilus, atalho já existente e preservado |
| `SUPER + Q`, `ALT + F4` | Fecha a janela |
| `SUPER + F`, `SUPER + SHIFT + F` | Alterna tela cheia |
| `SUPER + V`, `SUPER + W` | Alterna janela flutuante |
| `SUPER + H/J/K/L` e setas | Move o foco entre janelas |
| `SUPER + SHIFT + H/J/K/L` | Move a janela |
| `SUPER + ALT + H/J/K/L` | Redimensiona a janela |
| `SUPER + 1...9` | Muda de área de trabalho |
| `SUPER + SHIFT + 1...9` | Move a janela para a área de trabalho |
| `SUPER + TAB` | Área de trabalho anterior |
| `SUPER + SHIFT + TAB`, `SUPER + CTRL + TAB` | Área existente anterior ou seguinte |
| `SUPER + CTRL + H/L` | Foco no monitor à esquerda ou à direita |
| `SUPER + ALT + T` | Alterna a divisão do layout |
| `SUPER + S`, `SUPER + SHIFT + S` | Scratchpad `special:rice` |
| `SUPER + grave` | Terminal de acesso rápido do módulo de terminal |
| `SUPER + M` | Abre o submapa de confirmação de saída; `Return` sai, `Escape` cancela |
| `SUPER + SHIFT + M` | Saída direta, atalho já existente e preservado |
| `SUPER + SHIFT + R` | Recarrega a configuração |
| `PRINT` e variantes | Capturas de tela pelo módulo `screenshots` |
| `CTRL + ALT + L` | Bloqueia a sessão |
| Teclas de mídia, volume e brilho | Controle pelo `playerctl`, `wpctl` e `brightnessctl` |

`SUPER + R`, `SUPER + SPACE` e `SUPER + SHIFT + SPACE` ficam reservados em `config/keybindings/reserved.lua` e não têm ação.

## Comandos

```bash
rice hyprland status
rice hyprland validate
rice hyprland binds
rice hyprland windows
rice hyprland reload
rice workspace list
rice workspace switch 3
rice workspace move 3
rice workspace previous
rice workspace monitors
rice workspace scratchpad
```

## Instalação

```bash
rice install hyprland --dry-run
```

O arquivo ativo `~/.config/hypr/hyprland.lua` já existe. A instalação o trata como conflito e só o substitui com `--replace-conflicts --yes`, depois de salvá-lo em backup. A configuração passa a valer após `rice hyprland reload`, que não é executado automaticamente.

Remoção:

```bash
rice deployment uninstall hyprland --dry-run
```

Referência: https://wiki.hypr.land/
