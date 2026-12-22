# Relatório de implementação — experiência visual do terminal

Data: 20 de dezembro de 2026.

Projeto: `/home/gaab/Documentos/gitHub/RICE`.

A experiência Deep Atlantic foi aplicada à configuração ativa do Kitty e do Fish. O relatório anterior da infraestrutura funcional, `modules/terminal/IMPLEMENTATION-REPORT.md`, descreve a etapa em que a aparência ainda era preservada.

## Identidade visual

### Paleta final

A paleta central está em `modules/terminal/assets/deep-atlantic/palette.toml`.

| Token | Cor |
|---|---|
| Background | `#111B20` |
| Background Secondary | `#19272D` |
| Background Elevated | `#20343C` |
| Foreground | `#D6E1E5` |
| Muted | `#82949C` |
| Accent | `#83D6C3` |
| Accent Secondary | `#85BBD5` |
| Success | `#A5C995` |
| Warning | `#E5BF7A` |
| Error | `#E17E83` |
| Selection | `#29414A` |
| Border | `#33464D` |

Os contrastes estão em `docs/design-system.md`. O texto principal tem contraste de 13,12:1 sobre o fundo. O ANSI 8 tem 2,90:1, e a borda tem 1,77:1.

### Fonte

Fonte principal: IosevkaTerm Nerd Font, tamanho 15.0, com ligaduras desativadas.

Alternativa: JetBrainsMono Nerd Font.

A comparação está em `docs/typography.md`.

### Kitty

Versão: 0.41.1.

O arquivo `kitty/deep-atlantic/kitty.conf` importa os módulos de tipografia, aparência, cursor, abas, janelas, splits, scrollback, atalhos, integração do shell, notificações, gráficos e desempenho, e por último o tema.

Valores efetivos carregados de `~/.config/kitty/kitty.conf`:

| Opção | Valor |
|---|---|
| `font_family` | IosevkaTerm Nerd Font |
| `font_size` | 15.0 |
| `background` | `#111B20` |
| `foreground` | `#D6E1E5` |
| `background_opacity` | 1.0 |
| `dynamic_background_opacity` | não |
| `background_blur` | 0 |
| `cursor` | `#83D6C3`, beam, espessura 2.0, sem piscar |
| `cursor_trail` | 0 |
| `selection_background` | `#29414A` |
| `window_padding_width` | 14 |
| `scrollback_lines` | 10000 |
| `shell_integration` | enabled |
| `allow_remote_control` | no |
| `listen_on` | none |

O validador executado por `kitty +runpy` informou que a configuração ativa e a configuração do repositório são válidas.

### Abas

- Barra inferior, estilo `separator`.
- Modelo: ` {index:02d}  {activity_symbol}{bell_symbol}{title} `.
- Aba ativa em negrito, texto `#83D6C3` e fundo `#20343C`.
- Abas inativas com texto `#82949C` e fundo `#111B20`.
- Atividade em aba sem foco: `• `. Sino: `▲ `.
- A barra aparece a partir de duas abas.

A captura `docs/screenshots/deep-atlantic-tabs.png` mostra `01  RICE`, `02  RICE` e `03  HOMELAB`, com a primeira aba destacada.

Os títulos vêm de `fish_title`. No diretório do RICE, o título em repouso é `RICE`. Durante a execução de outro comando, o nome do comando é acrescentado.

### Splits

- Borda da janela ativa: `#83D6C3`.
- Bordas inativas: `#33464D`.
- Largura da borda: 1 pt, com bordas mínimas.
- Layouts: splits, stack, tall, fat, grid, horizontal e vertical.

Atalhos funcionais mantidos:

| Atalho | Ação |
|---|---|
| `ctrl+alt+enter` | split vertical |
| `ctrl+alt+shift+enter` | split horizontal |
| `ctrl+alt+setas` | foco entre splits |
| `ctrl+alt+shift+setas` | mover o split |

Atalhos adicionados:

| Atalho | Ação |
|---|---|
| `ctrl+alt+-` | diminuir a largura |
| `ctrl+alt+=` | aumentar a largura |
| `ctrl+alt+shift+-` | diminuir a altura |
| `ctrl+alt+shift+=` | aumentar a altura |
| `ctrl+alt+0` | restaurar o tamanho |
| `ctrl+alt+z` | alternar para o layout stack |

A captura `docs/screenshots/deep-atlantic-splits.png` mostra a borda verde-água ao redor do split em foco.

### Integração do shell, notificações e gráficos

`shell_integration enabled` habilita as marcas de prompt do Kitty. `ctrl+shift+z` e `ctrl+shift+x` navegam entre comandos, e `ctrl+shift+g` abre a saída do último comando. O clique esquerdo no prompt posiciona o cursor.

Notificações: `notify_on_cmd_finish invisible 15 notify`. A notificação é prevista para comandos de pelo menos 15 segundos que terminam enquanto a janela não está visível.

`rice notifications status` informa que nenhum daemon está registrado em `org.freedesktop.Notifications` e que o mako não está instalado. A exibição das notificações depende de um daemon disponível. Nenhum daemon foi instalado.

O protocolo gráfico funcionou dentro do Kitty. `kitten icat --detect-support` retornou `memory`, e a captura `docs/screenshots/deep-atlantic-graphics-fastfetch.png` mostra duas imagens de teste.

### Shaders

O Kitty 0.41.1 oferece `cursor_trail` e não oferece opção para carregar shaders de pós-processamento definidos pelo usuário.

`rice-terminal shader cursor-trail` abre uma janela separada com o rastro do cursor. A configuração principal mantém `cursor_trail 0`.

Inside the Matrix, Northern Lights, Spotlight e Pond Ripple não estão disponíveis como shaders do Kitty nesta versão. A disponibilidade está em `kitty/deep-atlantic/shaders/README.md`.

### Painéis

Os painéis existentes continuam disponíveis:

```bash
rice-terminal panel cava
rice-terminal panel btop
rice-terminal panel monitor
rice-terminal panel shell
```

`examples/panels/deep-atlantic.md` descreve os comandos que uma integração futura pode chamar. A Dynamic Island não foi desenvolvida.

### Controle remoto

A configuração global mantém `allow_remote_control no` e `listen_on none`. O perfil `kitty/profiles/remote-control.conf` mantém `allow_remote_control socket-only` e é usado somente por instâncias iniciadas explicitamente. O diretório `/run/user/1000/rice-terminal` tem permissão 700.

### Sessões

Sessões disponíveis: `general`, `development`, `homelab`, `ai-lab` e `media`.

Cada sessão define `RICE_SESSION` com `GENERAL`, `DEVELOPMENT`, `HOMELAB`, `AI LAB` ou `MEDIA`.

Os arquivos de sessão usam `cd ${HOME}`. Por isso, as janelas das sessões começam no diretório pessoal, e a janela de Git da sessão de desenvolvimento informa que o diretório não é um repositório quando o diretório pessoal não é um repositório.

Os workspaces do Hyprland não foram alterados. `~/.config/hypr/hyprland.lua` mantém o SHA-256 `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385`.

### Prompt

O Starship mostra duas linhas, com diretório, Git, ambientes e estado do comando anterior. À direita ficam a duração e a hora. O prompt transitório reduz o prompt anterior a `❯`, ou a `✗ ❯` depois de uma falha.

O gerenciador de pacotes do Node.js não aparece no prompt.

### Cores das ferramentas

| Ferramenta | Configuração |
|---|---|
| FZF | `config/fzf/config` |
| Atuin | `config/atuin/themes/deep-atlantic.toml` |
| Btop | `config/btop/themes/deep-atlantic.theme` |
| CAVA | `config/cava/config` |
| Fastfetch | `config/fastfetch/config.jsonc` |
| Delta | `config/delta/deep-atlantic.gitconfig` |
| Bat | `config/bat/config`, tema `ansi` |
| Eza | `config/eza/theme.yml` |
| Starship | `config/starship/starship.toml` |
| Kitty | `kitty/deep-atlantic/themes/deep-atlantic.conf` |

O Btop 1.3.2 reescreveu sua configuração ao sair e deixou `shown_boxes = "cpu mem net proc"`. A captura mostra CPU, memória, discos, rede e processos. A caixa separada da GPU não aparece. `show_gpu_info = "Auto"` permanece configurado.

A captura do CAVA feita anteriormente mostrou apenas a linha de base, sem atividade de áudio. O gradiente configurado não foi observado com áudio em reprodução.

## Shell Experience

| Item | Estado |
|---|---|
| Shell | Fish 4.0.2, shell de login `/usr/bin/fish`, mantido |
| Autocomplete | Sugestões e completions nativas do Fish; Carapace complementar para `mise`, `atuin`, `hyperfine` e `rice-terminal` |
| Histórico | Atuin 18.6.1, SQLite local, `Ctrl+R`, sincronização desativada, filtros de credenciais |
| Starship | 1.22.1, duas linhas e prompt transitório |
| FZF | 0.60, cores Deep Atlantic e seletores |
| Zoxide | 0.9.7, inicialização existente preservada; `z` e `zi` disponíveis |
| Mise | 2026.12.14, por shims, sem instalação automática |
| Abreviações | `gst`, `gco`, `glog`, `gd`, `gds`, `gbr`, `gsw`, `gstash`, `dps`, `dcu`, `dcd`, `dcl`, `jl`; abreviações anteriores mantidas |

Seletores: `cproj`, `sshpick`, `svc`, `gb`, `gdiffpick`, `gconflict`, `proc`, `dpick` e `jpick`.

Detalhes em `docs/shell-experience.md`.

### SSH

A multiplexação usa `ControlMaster auto`, com sockets em `~/.ssh/rice-control`, diretório com permissão 700. A verificação de chaves permanece `ask`. `ForwardAgent` é `no`.

`sshpick` insere `kitten ssh HOST` na linha. O exemplo de sessão persistente com tmux está em `config/ssh/hosts.example`.

### Git

O Delta é o paginador de diff por meio de um include marcado em `~/.gitconfig`. A identidade, os aliases e as opções de merge anteriores foram mantidos. `merge.conflictstyle` não foi definido pela integração.

## Ferramentas

### Instaladas nesta etapa

Instaladas em `~/.local/opt/rice-terminal/bin/`, com links em `~/.local/bin/`:

| Ferramenta | Versão |
|---|---|
| Atuin | 18.6.1 |
| Delta | 0.18.2 |
| Hyperfine | 1.19.0 |
| Just | 1.40.0 |
| Carapace | 1.8.6 |
| mise | 2026.12.14 |
| Watchexec | 2.9.1 |
| IosevkaTerm Nerd Font | Nerd Fonts 3.5.1 |

Origem e checksums em `docs/installation.md`.

### Já existentes

Kitty 0.41.1, Fish 4.0.2, Starship 1.22.1, FZF 0.60, Zoxide 0.9.7, Btop 1.3.2, CAVA, Fastfetch 2.40.4, Eza, Bat 0.25.0 e JetBrainsMono Nerd Font.

### Não instaladas

| Ferramenta | Motivo |
|---|---|
| Television | O pedido indica investigação como alternativa experimental e determina que não seja instalado como mecanismo concorrente do FZF. O comando `tv` não está disponível |
| Navi | O pedido determina que não seja instalado |
| Daemon de notificações | O pedido determina que não seja instalado um segundo daemon. Nenhum daemon está registrado atualmente |

O Kitty não foi atualizado.

## Arquivos

### Criados

- `modules/terminal/IMPLEMENTATION-VISUAL-REPORT.md`
- `modules/terminal/assets/deep-atlantic/palette.toml`
- `modules/terminal/assets/deep-atlantic/palette.env`
- `modules/terminal/kitty/deep-atlantic/kitty.conf`
- `modules/terminal/kitty/deep-atlantic/themes/deep-atlantic.conf`
- `modules/terminal/kitty/deep-atlantic/modules/appearance.conf`
- `modules/terminal/kitty/deep-atlantic/modules/typography.conf`
- `modules/terminal/kitty/deep-atlantic/modules/cursor.conf`
- `modules/terminal/kitty/deep-atlantic/modules/tabs.conf`
- `modules/terminal/kitty/deep-atlantic/modules/windows.conf`
- `modules/terminal/kitty/deep-atlantic/modules/splits.conf`
- `modules/terminal/kitty/deep-atlantic/modules/scrollback.conf`
- `modules/terminal/kitty/deep-atlantic/modules/keybindings.conf`
- `modules/terminal/kitty/deep-atlantic/modules/shell-integration.conf`
- `modules/terminal/kitty/deep-atlantic/modules/notifications.conf`
- `modules/terminal/kitty/deep-atlantic/modules/graphics.conf`
- `modules/terminal/kitty/deep-atlantic/modules/performance.conf`
- `modules/terminal/kitty/deep-atlantic/shaders/cursor-trail.conf`
- `modules/terminal/kitty/deep-atlantic/shaders/README.md`
- `modules/terminal/kitty/sessions/media.conf`
- `modules/terminal/config/starship/starship.toml`
- `modules/terminal/config/atuin/config.toml`
- `modules/terminal/config/atuin/themes/deep-atlantic.toml`
- `modules/terminal/config/fzf/config`
- `modules/terminal/config/mise/config.toml`
- `modules/terminal/config/carapace/config.yaml`
- `modules/terminal/config/btop/btop.conf`
- `modules/terminal/config/btop/themes/deep-atlantic.theme`
- `modules/terminal/config/cava/config`
- `modules/terminal/config/fastfetch/config.jsonc`
- `modules/terminal/config/delta/deep-atlantic.gitconfig`
- `modules/terminal/config/bat/config`
- `modules/terminal/config/eza/theme.yml`
- `modules/terminal/config/ssh/config`
- `modules/terminal/config/ssh/hosts.example`
- `modules/terminal/shell/common/abbreviations.conf`
- `modules/terminal/shell/common/aliases.conf`
- `modules/terminal/shell/common/functions.conf`
- `modules/terminal/shell/common/completions.conf`
- `modules/terminal/shell/common/environment.conf`
- `modules/terminal/shell/fish/conf.d/zz-rice-experience.fish`
- `modules/terminal/shell/fish/completions/rice-carapace.fish`
- `modules/terminal/shell/fish/functions/cproj.fish`
- `modules/terminal/shell/fish/functions/sshpick.fish`
- `modules/terminal/shell/fish/functions/svc.fish`
- `modules/terminal/shell/fish/functions/gb.fish`
- `modules/terminal/shell/fish/functions/gdiffpick.fish`
- `modules/terminal/shell/fish/functions/gconflict.fish`
- `modules/terminal/shell/fish/functions/proc.fish`
- `modules/terminal/shell/fish/functions/jpick.fish`
- `modules/terminal/shell/fish/functions/dpick.fish`
- `modules/terminal/scripts/benchmarks/benchmark.sh`
- `modules/terminal/scripts/pickers/command-palette.sh`
- `modules/terminal/scripts/utilities/shader.sh`
- `modules/terminal/experience/deploy.py`
- `modules/terminal/experience/deploy.sh`
- `modules/terminal/justfile`
- `modules/terminal/templates/mise/mise.toml`
- `modules/terminal/templates/just/justfile`
- `modules/terminal/templates/watchexec/README.md`
- `modules/terminal/examples/panels/deep-atlantic.md`
- `modules/terminal/docs/visual-audit.md`
- `modules/terminal/docs/design-system.md`
- `modules/terminal/docs/typography.md`
- `modules/terminal/docs/shell-experience.md`
- `modules/terminal/docs/performance.md`
- `modules/terminal/docs/installation.md`
- `modules/terminal/docs/screenshots/deep-atlantic-tabs.png`
- `modules/terminal/docs/screenshots/deep-atlantic-splits.png`
- `modules/terminal/docs/screenshots/deep-atlantic-graphics-fastfetch.png`
- `modules/terminal/docs/screenshots/deep-atlantic-delta.png`
- `modules/terminal/docs/screenshots/deep-atlantic-btop.png`
- `modules/terminal/docs/screenshots/deep-atlantic-atuin.png`
- `modules/terminal/docs/screenshots/deep-atlantic-palette.png`
- `modules/terminal/docs/screenshots/font-iosevkaterm.png`
- `modules/terminal/docs/screenshots/font-jetbrains.png`

### Modificados

- `core/rice_core/cli/main.py`: `rice` sem subcomando abre o menu FZF em terminal interativo.
- `modules/terminal/bin/rice-terminal`: sessão `media` e comandos `benchmark`, `doctor --performance`, `palette`, `shader`, `recipes` e `experience`.
- `modules/terminal/install.sh`: aplicação da experiência e reconhecimento de link para a origem com o mesmo conteúdo.
- `modules/terminal/uninstall.sh`: rollback da experiência antes da remoção funcional.
- `modules/terminal/kitty/sessions/general.conf`
- `modules/terminal/kitty/sessions/development.conf`
- `modules/terminal/kitty/sessions/homelab.conf`
- `modules/terminal/kitty/sessions/ai-lab.conf`
- `modules/terminal/README.md`
- `modules/terminal/module.yaml`

Alterações que já existiam antes desta tarefa e não pertencem a ela: `core/rice_core/cli/commands/deployment.py`, `core/rice_core/deployment/engine.py`, `docs/INSTALLATION.md`, `docs/MEDIA.md`, `docs/TESTING.md`, `docs/TROUBLESHOOTING.md`, `modules/screenshots/README.md`, `tests/unit/test_deployment.py` e o arquivo não rastreado `IMPLEMENTATION-REPORT.md`.

Nenhum commit foi criado.

## Performance

Baseline em `~/.local/state/rice/terminal/benchmarks/baseline-20261220-154008.json`.

Resultado final em `~/.local/state/rice/terminal/benchmarks/benchmark-all-20261220-160627.json`.

| Medição | Baseline | Final |
|---|---:|---:|
| Fish interativo | 24,75 ms | 45,84 ms |
| Prompt do Starship | 1,94 ms | 6,42 ms |
| Bash interativo | 254,05 ms | 248,62 ms |
| Zsh interativo | 38,97 ms | 36,58 ms |
| `rice --help` | 160,52 ms | 152,77 ms |

O Fish interativo permaneceu abaixo de 150 ms, com aumento de 21,09 ms.

Outras medianas finais:

| Medição | Mediana |
|---|---:|
| Kitty: carregamento da configuração | 238,71 ms |
| Atuin: inicialização do Fish | 30,56 ms |
| Carapace: completion de mise | 15,90 ms |
| Fish: completion de git | 64,29 ms |
| Mise: ambiente do diretório | 6,54 ms |
| Zoxide: navegação para rice | 1,14 ms |

Detalhes em `docs/performance.md`.

## Validação

| Verificação | Resultado |
|---|---|
| Configuração ativa do Kitty | válida |
| Configuração Deep Atlantic do repositório | válida |
| Sintaxe dos arquivos do Fish | válida |
| `just validate-kitty` e `just check-fish` | código 0 |
| `python3 -m unittest discover -s tests -t .` | 111 testes, OK |
| `rice-terminal experience verify` | código 0 |
| `rice-terminal experience diff` | nenhuma diferença |
| Segunda execução do deployment em diretório temporário | 0 alterações |
| Rollback em diretório temporário | checksums originais de `kitty.conf`, `theme.conf`, Starship, CAVA, Fastfetch, `.gitconfig` e `.ssh/config` restaurados |
| Arquivo substituído pelo usuário antes do rollback | preservado, com aviso |
| `mise settings` | sem aviso de campo desconhecido; `auto_install false` e `shims.untrusted_config "error"` |
| Prompt com status 7 | mostrou `✗ 7` |
| Prompt à direita com duração de 3 s | mostrou `3s · 16:03:16` |
| Título em repouso no RICE | `RICE` |
| `gconflict` | seleção inseriu `nvim 'arquivo com espaço.txt'`; Esc deixou a linha vazia; o conflito permaneceu |

### Problemas corrigidos durante a validação

- O título era sobrescrito pela função padrão do Fish. O título passou a ser definido em `fish_title`.
- Em repouso, o título incluía `· fish`, porque o Fish informava o nome `fish` com espaço no final. O nome passou a ser normalizado antes da comparação.
- As pré-visualizações de `sshpick`, `dpick` e `cproj` usavam sintaxe incompatível com o Fish usado pelo FZF.
- O comando de efeitos instalado procurava os shaders em um caminho ausente.
- A receita `deploy-plan` executava `deploy.sh` diretamente, e o arquivo não tem bit de execução. A receita passou a usar `bash`.
- Os comandos `rice-terminal experience diff` e `deploy`, executados pela cópia instalada, procuravam as fontes em `~/.local/share/rice-terminal`. O deployment passou a localizar as fontes no repositório pelo link implantado ou pelo manifesto.
- O instalador funcional avisava que a sessão `media` havia sido modificada, embora o link apontasse para o arquivo do repositório com o mesmo conteúdo. O instalador passou a reconhecer esse caso.
- O Btop reescrevia sua configuração. O arquivo do repositório passou a ter o conteúdo gravado pelo Btop.
- O mise rejeitava chaves literais com ponto. As opções passaram a usar tabelas aninhadas.
- A configuração do Delta alterava `merge.conflictStyle` e `diff.colorMoved`. Essas opções foram removidas da integração.

Durante um teste de rollback em diretório temporário, uma alteração foi acrescentada por meio do link de `~/.config/bat/config` e chegou ao arquivo do repositório. A linha `# alteração do usuário` foi removida, e o arquivo voltou ao conteúdo anterior. A verificação do deployment terminou com código 0 depois disso.

### Pendências e limitações

- Não há daemon de notificações registrado. As notificações de comandos demorados estão configuradas, mas sua exibição não pôde ser confirmada.
- O Kitty 0.41.1 não oferece shaders de pós-processamento configuráveis.
- A caixa separada de GPU do Btop não aparece na captura.
- O gradiente do CAVA não foi observado com áudio em reprodução.
- O prompt não mostra o gerenciador de pacotes do Node.js.
- As janelas do Kitty iniciadas antes da aplicação mantêm shells que carregaram a configuração anterior do Fish. Um novo shell carrega a integração atual.
- A sugestão automática do Fish usa `#82949C`, com contraste de 5,55:1. O ANSI 8 continua com contraste de 2,90:1.
- A desinstalação real não foi executada na configuração ativa. A simulação `./uninstall.sh --dry-run` prevê a restauração da sessão `media` pelo rollback da experiência e, em seguida, a remoção do arquivo criado pelo módulo. Ela terminou com 0 itens preservados. Antes da correção, essa simulação informava que a sessão seria preservada por ter sido modificada.

## Deployment

Estado final:

- `rice-terminal experience verify`: código 0, com todos os destinos registrados em OK.
- `rice-terminal experience diff`: `Nenhuma diferença entre o repositório e os destinos gerenciados.`
- Manifesto: `~/.local/state/rice/terminal/experience/manifest.json`.
- Originais: `~/.local/state/rice/terminal/experience/original/`.

Os destinos aplicados estão listados em `docs/installation.md`.

Rollback:

```bash
rice-terminal experience rollback --dry-run
rice-terminal experience rollback
```

Backups:

- `~/.local/state/rice/terminal/backups/pre-deep-atlantic-20261220-154008`
- `~/.local/state/rice/terminal/backups/before-apply-20261220-154907`
- `~/.local/state/rice-terminal/backups/`
