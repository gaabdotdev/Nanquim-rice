# Auditoria visual — Deep Atlantic

Data: 20 de dezembro de 2026.

A auditoria parte da configuração ativa registrada antes da aplicação do Deep Atlantic e da auditoria anterior em `docs/original-config-audit.md`.

## Estado anterior

### Kitty

`~/.config/kitty/kitty.conf` tinha o SHA-256 `d1e3e11e0cb05ff7e55a43d0f8de751eb9f4967624fde9981e672aeaf7b22792`.

| Item | Valor anterior |
|---|---|
| Fonte | `JetBrainsMono Nerd Font` |
| Tamanho | `16.0` |
| Padding | `27` em todos os lados |
| Opacidade | `background_opacity 0.8`, `dynamic_background_opacity yes` |
| Fundo definido em `kitty.conf` | `#000000` |
| Texto definido em `kitty.conf` | `#bfc5d0` |
| Seleção definida em `kitty.conf` | fundo `#ced4df`, texto `#101010` |
| Cursor | forma `beam`, espessura `5.0`, piscar `0.5`, `cursor_trail 3` |
| Abas | ativa com fundo `#ced4df` e texto `#101010`; inativa com fundo `#101010` e texto `#bfc5d0` |
| Paleta ANSI em `kitty.conf` | MONOCHROME |
| Include final | `include theme.conf` |

`~/.config/kitty/theme.conf`, SHA-256 `59afb485f3f7ba20493d4236d872d053e0a4423b70c896a35956bae811ade3c9`, é gerado pela paleta Fav do Panacea:

```conf
foreground #e5d1c5
background #1b2b34
cursor #c65a47
```

Como esse include ficava no final, os valores efetivos eram fundo `#1b2b34`, texto `#e5d1c5` e cursor `#c65a47`. O fundo era azul-acinzentado escuro, com texto claro.

`kitty.conf` não definia `scrollback_lines`, posição da barra de abas, modelo de título das abas, bordas dos splits, notificações de comandos nem integração do shell. A configuração funcional do módulo, incluída depois pelo bloco `rice-terminal`, ativou `shell_integration enabled` e os atalhos de splits.

O controle remoto efetivo era `allow_remote_control no` e `listen_on none`.

### Shell e prompt

O shell de login é o Fish 4.0.2.

`~/.config/fish/functions/fish_prompt.fish` definia um prompt de uma linha com diretório abreviado, branch do Git, jobs em segundo plano e um separador que mudava de cor quando o comando anterior falhava.

`~/.config/fish/config.fish` já tinha:

- aliases do eza com ícones: `ls`, `ll`, `la` e `lt`;
- Zoxide com `zoxide init --cmd cd fish`;
- alias `cat` para `bat --paging=never` e `BAT_THEME ansi`;
- abreviações de Git `gs`, `ga`, `gc` e `gp`;
- abreviações de pacman e yay;
- abreviação `ff` para fastfetch.

`~/.config/starship/starship.toml` usava a paleta `quickshell`, com usuário e diretório em blocos coloridos. Esse arquivo era usado pelo Zsh. O prompt ativo do Fish era a função `fish_prompt`.

### Ferramentas

| Ferramenta | Estado anterior |
|---|---|
| CAVA | `~/.config/cava/config` mantinha as opções de cor comentadas. SHA-256 `3e3a429f14f616d71c41f8d4577b272a5cde90e5026e340e6bc504ca3439e6de` |
| Fastfetch | configuração existente com SHA-256 `ba780ed4e69441008e96fe9b8862620b16ecc3c4d214268d25774692f6063d25` |
| Btop | havia `btop.log` e os temas `dynamic.theme` e `quickshell.theme` |
| Git | `~/.gitconfig` não definia paginador de diff. SHA-256 `b534333a5d2cb5d6adde2f017e342b8d2526fa8b98c9dab25b8b6ec9d0d31753` |
| Atuin | havia um arquivo de configuração com as opções padrão comentadas; o executável não estava disponível no baseline |
| SSH | `~/.ssh/config` definia `Host github.com`, usuário `git`, `IdentityFile` e `IdentitiesOnly yes` |

## Preservado

- O conteúdo original de `~/.config/kitty/kitty.conf` permanece no início do arquivo. O bloco Deep Atlantic foi acrescentado no final e prevalece sobre as opções anteriores.
- `~/.config/kitty/theme.conf` permanece com o SHA-256 original. O bloco Deep Atlantic é incluído depois dele.
- A forma `beam` do cursor foi mantida.
- A configuração funcional em `~/.config/kitty/rice/` e seus atalhos de criação, navegação e movimentação de splits foram mantidos.
- O controle remoto global continua `allow_remote_control no` e `listen_on none`. O perfil separado continua usando `allow_remote_control socket-only`.
- `~/.config/fish/config.fish` permanece com o SHA-256 `0c5c42637bb8246dcafecd6c6d2ca9f906b891a92d094a636d514805e3dee7b2`.
- O arquivo do prompt anterior do Fish permanece no disco. O Starship passa a definir `fish_prompt` depois dele.
- Os aliases do eza, a inicialização existente do Zoxide, o alias do bat e as abreviações existentes foram mantidos.
- A identidade do usuário, `init.defaultBranch`, `pull.rebase` e os aliases `log1` e `co` de `~/.gitconfig` foram mantidos.
- A entrada `Host github.com` de `~/.ssh/config` foi mantida, incluindo `IdentitiesOnly yes`.
- Os temas anteriores do Btop, `dynamic.theme` e `quickshell.theme`, continuam em `~/.config/btop/themes/`.
- Os arquivos visuais antigos do módulo, em `kitty/kitty.conf`, `kitty/modules/`, `assets/palette.conf` e `cava/config`, não foram apagados.
- `~/.config/hypr/hyprland.lua` permanece com o SHA-256 `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385`.
- O shell de login continua `/usr/bin/fish`.

## Alterado

| Item | Antes | Deep Atlantic |
|---|---|---|
| Fonte | JetBrainsMono Nerd Font | IosevkaTerm Nerd Font |
| Tamanho | 16.0 | 15.0 |
| Fundo efetivo | `#1b2b34` | `#111B20` |
| Texto efetivo | `#e5d1c5` | `#D6E1E5` |
| Cursor | `#c65a47`, espessura 5.0, piscar 0.5, rastro 3 | `#83D6C3`, espessura 2.0, sem piscar, rastro 0 |
| Opacidade | 0.8, dinâmica | 1.0, sem opacidade dinâmica, blur 0 |
| Padding | 27 | 14 |
| Seleção | fundo `#ced4df`, texto `#101010` | fundo `#29414A`, texto `#D6E1E5` |
| Paleta ANSI | monocromática | cores semânticas do Deep Atlantic |
| Abas | fundo claro na aba ativa | índice com dois dígitos, título contextual, aba ativa em verde-água sobre `#20343C`, barra inferior |
| Prompt do Fish | uma linha, função própria | Starship em duas linhas, com prompt transitório |
| CAVA | cores comentadas | gradiente Deep Atlantic |
| Fastfetch | configuração anterior | módulos e cores do Deep Atlantic |
| Git | sem paginador de diff | Delta incluído por bloco marcado |
| Ligaduras | sem diretiva em `kitty.conf` | `disable_ligatures always` |
| Scrollback | sem diretiva em `kitty.conf` | 10000 linhas |

## Removido do comportamento efetivo

Estes comportamentos deixaram de valer porque a configuração posterior os substitui. Os arquivos originais continuam disponíveis nos backups.

- Transparência de 0.8 e opacidade dinâmica.
- Rastro permanente do cursor.
- Cursor laranja `#c65a47`.
- Paleta ANSI monocromática.
- Prompt de uma linha do Fish durante a sessão interativa.
- Paleta `quickshell` do Starship anterior.

## Backups

| Backup | Conteúdo |
|---|---|
| `~/.local/state/rice/terminal/backups/pre-deep-atlantic-20261220-154008` | Configurações ativas anteriores, incluindo Kitty, tema, Fish, Starship, CAVA, Fastfetch, Btop, Git, SSH, Hyprland e o módulo de terminal do repositório. Inclui `SHA256SUMS` |
| `~/.local/state/rice/terminal/backups/before-apply-20261220-154907` | Estado imediatamente anterior à aplicação |
| `~/.local/state/rice/terminal/experience/original/` | Estado anterior de cada destino alterado pelo deployment da experiência |
| `~/.local/state/rice-terminal/backups/20261220-154907-1132108` | Backup do instalador funcional |
| `~/.local/state/rice-terminal/backups/20261220-155510-1166499` | Backup posterior do instalador funcional |
| `~/.local/state/rice/terminal/backups/btop-normalized-20261220-155950` | Configuração do Btop antes e depois da normalização feita pelo próprio Btop |

## Capturas

As capturas estão em `modules/terminal/docs/screenshots/`:

- `deep-atlantic-tabs.png`: listagem com ícones do eza, diff e abas `01  RICE`, `02  RICE`, `03  HOMELAB`.
- `deep-atlantic-splits.png`: dois splits, com a borda verde-água na janela em foco e prompt transitório na janela da esquerda.
- `deep-atlantic-graphics-fastfetch.png`: imagens exibidas por `kitten icat` e saída do Fastfetch.
- `deep-atlantic-delta.png`: diff exibido pelo Delta.
- `deep-atlantic-btop.png`: Btop com CPU, memória, discos, rede e processos.
- `deep-atlantic-atuin.png`: busca do Atuin com duração, tempo relativo e códigos de saída.
- `deep-atlantic-palette.png`: menu de comandos do `rice` com FZF.
- `font-iosevkaterm.png` e `font-jetbrains.png`: comparação tipográfica.
