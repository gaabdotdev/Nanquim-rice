# 03 — Auditoria do Hyprland

Prioridade: P0.

Resultado: **PASS com limitações documentadas**.

O Hyprland instalado é a versão 0.55.2. A sessão está em Wayland, com `XDG_CURRENT_DESKTOP=Hyprland`, no terminal virtual 2.

## Configuração

| Configuração | Arquivo | Validação |
|---|---|---|
| Ativa | `~/.config/hypr/hyprland.lua` | `Hyprland --verify-config`: `config ok` |
| Repositório | `modules/hyprland/config/hyprland.lua` | `Hyprland --verify-config`: `config ok` |

`hyprctl configerrors` não retornou erros.

A configuração ativa é um arquivo comum, externo ao deployment do RICE. Ela importa:

- `modules.environment`
- `modules.monitor`
- `modules.input`
- `modules.keybinds`
- `modules.autostart`

Esses cinco arquivos existem em `~/.config/hypr/modules/`.

A configuração do repositório importa os arquivos modulares de ambiente, monitores, entrada, workspaces, atalhos, regras de janelas, autostart, programas e integrações. Os destinos desses arquivos ainda não existem em `~/.config/hypr`, porque o deployment do módulo Hyprland não foi aplicado.

Hashes da configuração ativa ao final da auditoria:

| Arquivo | SHA-256 |
|---|---|
| `~/.config/hypr/hyprland.lua` | `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385` |
| `~/.config/hypr/modules/autostart.lua` | `51b58df292e0c3b6e72dedebb10755264173dc2048c27971500c7dfb5cc31f20` |
| `~/.config/hypr/modules/environment.lua` | `a0308007d1924553326c72aa494fb305542a9db2606c2ea93466312afdbe62b2` |
| `~/.config/hypr/modules/input.lua` | `f17d5beaa14bc88122263b45a7878e211fe962d5055f07386a71d3a25015d025` |
| `~/.config/hypr/modules/keybinds.lua` | `655f4ba3ecd24080022793055e178435ce37b5f18cfc0dbe4efd2bbeff8bd781` |
| `~/.config/hypr/modules/monitor.lua` | `2f82553423747f7aef393cb9459c88e84f460107e5a4c102336bb81a9bc70ef2` |
| `~/.config/hypr/scripts/screenshot-area.sh` | `34a99da262818a7462a732f2c9d41846d3f858777af0ed0e7839e850bb6ce0a8` |

Os hashes são iguais aos registrados no início da auditoria. `hyprctl reload` retornou `ok`, e os hashes permaneceram iguais.

## Atalhos ativos

`hyprctl binds -j` registrou 43 atalhos ativos. Não há combinação duplicada.

| Função | Atalho ativo | Situação |
|---|---|---|
| Abrir Kitty | `SUPER + Return` | Configurado; comando `kitty` disponível |
| Abrir Nautilus | `SUPER + E` | Configurado |
| Fechar janela | `SUPER + Q`, `ALT + F4` | Configurado; fechamento testado em janelas temporárias |
| Sair do Hyprland | `SUPER + SHIFT + M` | Configurado; não executado para preservar a sessão |
| Recarregar | `SUPER + SHIFT + R` | Configurado; `hyprctl reload` executado com sucesso |
| Captura de área | `SUPER + SHIFT + S` | Executa `~/.config/hypr/scripts/screenshot-area.sh` |
| Workspaces 1 a 9 | `SUPER + 1` a `SUPER + 9` | Configurado |
| Mover janela para workspace | `SUPER + SHIFT + 1` a `SUPER + SHIFT + 9` | Configurado |
| Navegação por setas | `SUPER + setas` | Configurado |
| Mover e redimensionar com mouse | `SUPER + botão esquerdo`, `SUPER + botão direito` | Configurado |
| Floating | `SUPER + W` | Configurado |
| Fullscreen | `SUPER + SHIFT + F` | Configurado |
| Volume e mudo | Teclas XF86 de volume, mudo e microfone | Configurado; `wpctl` disponível |
| Brilho | `XF86MonBrightnessUp`, `XF86MonBrightnessDown` | Configurado; não há dispositivo de retroiluminação |
| Mídia | Teclas XF86 de próxima, pausa, reprodução e anterior | Configurado; `playerctl` disponível |
| Navegação H/J/K/L | Ausente na configuração ativa | Existe na configuração do repositório |
| Bloqueio manual | Ausente na configuração ativa | O repositório define `CTRL + ALT + L` para `rice lock` |
| Captura por PRINT | Ausente na configuração ativa | O repositório define PRINT e combinações com PRINT |

As ações de foco, movimentação, redimensionamento, floating, fullscreen e workspaces foram executadas pelo IPC do Hyprland por meio dos comandos do RICE. As teclas físicas não foram injetadas. O resultado confirma que as ações funcionam; a entrega do evento de teclado pelo atalho não foi observada diretamente.

### Conflito de atalho

Na configuração ativa, `SUPER + SHIFT + S` captura uma área da tela.

Em `modules/hyprland/config/keybindings/window-management.lua`, a mesma combinação move a janela para `special:rice`.

A configuração do repositório não foi aplicada. O comportamento ativo de captura foi preservado. A aplicação futura dessa configuração mudaria a função do atalho e exige decisão do usuário.

### Atalhos reservados

`modules/hyprland/config/keybindings/reserved.lua` reserva `SUPER + R`, `SUPER + SPACE` e `SUPER + SHIFT + SPACE` sem atribuição. A configuração ativa também não atribui essas combinações.

## Workspaces

| Teste | Resultado |
|---|---|
| Alternar para os workspaces 1 a 9 com `rice workspace switch` | PASS |
| `rice workspace previous`, do workspace 9 para o 8 | PASS |
| Destinos inválidos `0` e `x;bad` | Código 2, rejeitados |
| Mover janela para o workspace 8 sem acompanhar | PASS |
| Mover janela para o workspace 9 com `--follow` | PASS |
| Scratchpad `special:rice` | Apareceu após a alternância e desapareceu após a segunda alternância |
| Workspace ao final | 1 |

## Monitores

| Monitor | Estado | Resolução | Frequência | Escala | Transformação | Posição |
|---|---|---|---|---|---|---|
| HDMI-A-1, LG Electronics LG FULL HD | Conectado | 1920x1080 | 74.973 Hz | 1.00 | 0 | 0x0 |

DP-1, DP-2 e HDMI-A-2 estavam desconectados. O VRR do HDMI-A-1 estava ativo.

O foco para o monitor à esquerda e à direita retornou `warning: hl.focus.monitor: monitor not found`.

| Teste | Resultado |
|---|---|
| Identificação do monitor conectado | PASS |
| Foco entre monitores | NOT_AVAILABLE: há um monitor conectado |
| Reconexão de monitor externo | NOT_TESTED: nenhum monitor foi desconectado |
| Comportamento sem monitor externo | PASS para o estado atual, com apenas HDMI-A-1 conectado |

Nenhuma resolução foi alterada.

## Janelas

Duas janelas temporárias do Kitty, com classes `rice-audit-a` e `rice-audit-b`, foram criadas no workspace 9.

| Teste | Resultado |
|---|---|
| Criação | PASS |
| Foco por endereço | PASS; selecionou `rice-audit-b` |
| Floating | PASS; a janela B passou a flutuar e voltou ao modo tiled |
| Fullscreen | PASS; valor 2 e tamanho 1920x1080, depois retornou ao estado anterior |
| Foco direcional | PASS |
| Movimentação horizontal | PASS; as posições foram trocadas |
| Movimentação vertical | Os comandos retornaram `ok`; a posição horizontal permaneceu igual |
| Redimensionamento flutuante | PASS; largura de 950 para 990 |
| Fechamento | PASS; nenhuma janela de teste permaneceu |
| Regras de diálogos e aplicações transitórias | NOT_TESTED interativamente |

As janelas restantes ao final foram o Kitty no workspace 2 e o Brave no workspace 1.

## Sessão

| Item | Resultado |
|---|---|
| Compositor | `Hyprland --watchdog-fd 4`, PID 2703 |
| Inicialização | `start-hyprland`, iniciado por `gdm-wayland-session` |
| Autostart ativo | `udiskie --no-notify --no-tray` |
| Agente Polkit | Iniciado pelo serviço de usuário `hyprpolkitagent.service` |
| Recarregamento | `hyprctl reload`: `ok` |
| Ambiente | Wayland, `WAYLAND_DISPLAY=wayland-1` |
| Layout de teclado ativo | `br`, variante `abnt2` |
| Dependência de componentes visuais futuros | Nenhuma; o compositor funciona com a configuração ativa |

A sessão não foi encerrada e a máquina não foi reiniciada.

## Limitações

- A configuração ativa do Hyprland não tem origem no deployment do repositório.
- A configuração ativa não contém navegação H/J/K/L, atalho de bloqueio nem atalhos PRINT.
- Existe conflito entre a captura ativa em `SUPER + SHIFT + S` e a ação do repositório.
- Há somente um monitor conectado.
- O controle de brilho não tem dispositivo disponível nesta máquina.
