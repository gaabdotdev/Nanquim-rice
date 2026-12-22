# Auditoria da configuração original

Auditoria feita em 20 de dezembro de 2026, antes de qualquer instalação do módulo na configuração ativa.

## Kitty ativo

Diretório `~/.config/kitty/`:

| Arquivo | SHA-256 |
|---|---|
| `kitty.conf` | `d1e3e11e0cb05ff7e55a43d0f8de751eb9f4967624fde9981e672aeaf7b22792` |
| `theme.conf` | `59afb485f3f7ba20493d4236d872d053e0a4423b70c896a35956bae811ade3c9` |

`kitty.conf` contém a configuração MONOCHROME do Panacea:

- fonte `JetBrainsMono Nerd Font`, tamanho `16.0`;
- `window_padding_width 27`;
- `background_opacity 0.8` e `dynamic_background_opacity yes`;
- cursor `beam`, espessura `5.0`, `cursor_trail 3`;
- cores das abas e paleta ANSI MONOCHROME;
- `include theme.conf` no final.

`theme.conf` contém a paleta Fav do Panacea:

```conf
foreground #e5d1c5
background #1b2b34
cursor #c65a47
```

Valores efetivos carregados pelo analisador do Kitty 0.41.1:

| Opção | Valor |
|---|---|
| `font_family` | JetBrainsMono Nerd Font |
| `font_size` | 16.0 |
| `background` | Color(27, 43, 52), `#1b2b34` |
| `foreground` | Color(229, 209, 197), `#e5d1c5` |
| `cursor` | Color(198, 90, 71), `#c65a47` |
| `background_opacity` | 0.8 |
| `window_padding_width` | 27 em todos os lados |
| `allow_remote_control` | no |
| `listen_on` | none |

Não havia diretório `~/.config/kitty/rice/` nem bloco `rice-terminal` em `kitty.conf`.

## Preservação

O instalador não copia `kitty/kitty.conf`, os módulos visuais de `kitty/modules/`, `assets/palette.conf` nem `cava/config` para a configuração do usuário.

Na instalação simulada em um diretório pessoal temporário, com cópias de `kitty.conf` e `theme.conf`, o conteúdo original de `kitty.conf` permaneceu e o bloco marcado foi acrescentado depois de `include theme.conf`. Os valores visuais efetivos carregados dessa configuração combinada foram iguais aos valores registrados antes da implementação. `allow_remote_control` continuou `no`.

Depois da desinstalação simulada, `kitty.conf` voltou a ter o mesmo SHA-256 do arquivo original.

## CAVA

`~/.config/cava/config` existe e mantém as opções de cor comentadas, com os comentários indicando o comportamento padrão. As opções de método de entrada também estão comentadas. O arquivo tem SHA-256 `3e3a429f14f616d71c41f8d4577b272a5cde90e5026e340e6bc504ca3439e6de`.

O instalador preserva esse arquivo. O arquivo `cava/config` do módulo define cores e não é instalado.

## Shell

| Arquivo | SHA-256 |
|---|---|
| `~/.config/fish/config.fish` | `0c5c42637bb8246dcafecd6c6d2ca9f906b891a92d094a636d514805e3dee7b2` |
| `~/.bashrc` | `bff16441f0bdc7d43a5387eb89622241ec93c630777e568a389e49c97aade1a4` |
| `~/.zshrc` | `14add191aff37ebdf0c74dacbcc40fe2c2c49e7b2bbb24690e198ca34af16b6b` |

`~/.config/fish/config.fish` já inicializa o Zoxide com `zoxide init --cmd cd fish`. A integração complementar do Fish verifica essa inicialização e não a repete.

`~/.bashrc` contém um bloco `noctis-kitty-setup` que carrega a integração do Kitty para Bash e os atalhos do fzf. A integração complementar do Bash só carrega os atalhos do fzf quando eles ainda não estão definidos.

`~/.zshrc` já inicializa o Zoxide e configura o fzf-tab.

O shell de login é o Fish. Com `--shell auto`, somente a integração do Fish é instalada.

## Git

`~/.gitconfig` tem SHA-256 `b534333a5d2cb5d6adde2f017e342b8d2526fa8b98c9dab25b8b6ec9d0d31753`. Não há ferramenta de diff configurada. A integração com `kitten diff` usa opções `git -c` somente durante a execução.

## Hyprland

| Arquivo | SHA-256 |
|---|---|
| `~/.config/hypr/modules/keybinds.lua` | `b93128574af6cec1e395f3caf4de8c9c8561e252c033416f679ce652a2f9a6c4` |
| `~/.config/hypr/hyprland.lua` | `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385` |

`SUPER + Return` abre o Kitty. `SUPER + E` abre o Nautilus. O módulo não altera esses arquivos. O exemplo de atalhos fica em `examples/hyprland/quick-access.lua`, comentado.

## Arquivos visuais do módulo

Os arquivos visuais existentes no módulo foram mantidos sem alteração:

- `kitty/kitty.conf`
- `kitty/modules/fonts.conf`
- `kitty/modules/colors.conf`
- `kitty/modules/appearance.conf`
- `kitty/modules/behavior.conf`
- `kitty/modules/keybinds.conf`
- `kitty/modules/shell-integration.conf`
- `assets/palette.conf`
- `cava/config`
