# Design system — Deep Atlantic

A paleta central está em:

- `modules/terminal/assets/deep-atlantic/palette.toml`
- `modules/terminal/assets/deep-atlantic/palette.env`

O deployment liga esse diretório a `~/.config/rice-terminal/deep-atlantic`.

## Tokens

| Token | Cor | Aplicação |
|---|---|---|
| `background` | `#111B20` | Fundo principal |
| `background_secondary` | `#19272D` | Camadas secundárias e ANSI preto |
| `background_elevated` | `#20343C` | Aba ativa e elementos elevados |
| `foreground` | `#D6E1E5` | Texto principal |
| `muted` | `#82949C` | Texto secundário |
| `accent` | `#83D6C3` | Verde-água: cursor, foco, prompt e aba ativa |
| `accent_secondary` | `#85BBD5` | Azul glacial: branch, diretórios e links |
| `success` | `#A5C995` | Sucesso e linhas adicionadas |
| `warning` | `#E5BF7A` | Alertas |
| `error` | `#E17E83` | Erros e linhas removidas |
| `selection` | `#29414A` | Seleção |
| `border` | `#33464D` | Divisórias e bordas inativas |

As cores de referência foram mantidas.

Variações derivadas, registradas em `[derived]`:

| Nome | Cor | Uso |
|---|---|---|
| `foreground_dim` | `#A9BAC1` | Números de tamanho no Eza |
| `ansi_bright_black` | `#52666E` | ANSI 8, números de linha do Delta e pontuação do Eza |
| `ansi_magenta` | `#A7A6C9` | ANSI 5 |
| `ansi_bright_magenta` | `#BEBBD8` | ANSI 13 |
| `ansi_bright_red` | `#ED979B` | ANSI 9 |
| `ansi_bright_green` | `#B9D9AA` | ANSI 10 |
| `ansi_bright_yellow` | `#EFD09A` | ANSI 11 |
| `ansi_bright_blue` | `#A3CEE2` | ANSI 12 |
| `ansi_bright_cyan` | `#A1E2D3` | ANSI 14 e topo do gradiente do CAVA |
| `ansi_white` | `#C3D0D5` | ANSI 7 |
| `ansi_bright_white` | `#E7EEF0` | ANSI 15 |
| `diff_added_background` | `#1B302C` | Fundo de linhas adicionadas |
| `diff_removed_background` | `#35262B` | Fundo de linhas removidas |
| `diff_changed_background` | `#2D2C24` | Fundo de linhas alteradas |

## Propagação

Cada ferramenta tem um arquivo próprio. Os valores repetem os tokens centrais.

| Ferramenta | Arquivo | Aplicação |
|---|---|---|
| Kitty | `kitty/deep-atlantic/themes/deep-atlantic.conf` | Fundo, texto, cursor, seleção, abas, bordas e ANSI |
| Starship | `config/starship/starship.toml` | Paleta `deep_atlantic` |
| FZF | `config/fzf/config` | Fundo, seleção, destaque, prompt e borda |
| Atuin | `config/atuin/themes/deep-atlantic.toml` | Texto, destaque, alertas e sintaxe |
| Btop | `config/btop/themes/deep-atlantic.theme` | Caixas, gráficos, seleção e processos |
| CAVA | `config/cava/config` | Gradiente `#33464D`, `#85BBD5`, `#83D6C3`, `#A1E2D3` |
| Fastfetch | `config/fastfetch/config.jsonc` | Chaves em ANSI 36, que corresponde ao verde-água, e ANSI 34, que corresponde ao azul glacial |
| Delta | `config/delta/deep-atlantic.gitconfig` | Fundos de diff, números de linha e cabeçalhos |
| Bat | `config/bat/config` | Tema `ansi`, que usa as cores ANSI do Kitty |
| Eza | `config/eza/theme.yml` | Tipos de arquivo, permissões, Git e tamanhos |
| Fish | `shell/fish/conf.d/zz-rice-experience.fish` | Cores da edição de linha e do pager |

## Hierarquia

- O texto principal usa `#D6E1E5`.
- Informações secundárias, como duração, hora, descrições de completion e abas inativas, usam `#82949C`.
- O verde-água aparece no cursor, no símbolo do prompt, no foco do split e no texto da aba ativa.
- O azul glacial identifica a branch, o nome do projeto no caminho e os diretórios do Eza.
- Falhas usam `#E17E83` e também o símbolo `✗`.
- Conflitos do Git aparecem com a palavra `conflito`.
- Alterações do Git usam símbolos como `~`, `+`, `-` e `?`.

## Contraste

Razões calculadas pela luminância relativa WCAG:

| Combinação | Contraste |
|---|---|
| Texto `#D6E1E5` sobre `#111B20` | 13,12:1 |
| Texto secundário `#82949C` sobre `#111B20` | 5,55:1 |
| Verde-água `#83D6C3` sobre `#111B20` | 10,30:1 |
| Azul glacial `#85BBD5` sobre `#111B20` | 8,38:1 |
| Sucesso `#A5C995` sobre `#111B20` | 9,48:1 |
| Alerta `#E5BF7A` sobre `#111B20` | 10,04:1 |
| Erro `#E17E83` sobre `#111B20` | 6,25:1 |
| Texto secundário mais claro `#A9BAC1` sobre `#111B20` | 8,72:1 |
| Texto `#D6E1E5` sobre seleção `#29414A` | 8,09:1 |
| Verde-água da aba ativa sobre `#20343C` | 7,65:1 |
| Texto do cursor `#111B20` sobre cursor `#83D6C3` | 10,30:1 |
| Texto secundário `#82949C` sobre `#20343C` | 4,12:1 |
| Erro `#E17E83` sobre seleção `#29414A` | 3,85:1 |
| ANSI 8 `#52666E` sobre `#111B20` | 2,90:1 |
| Borda `#33464D` sobre `#111B20` | 1,77:1 |

O texto principal, o texto secundário sobre o fundo principal, os acentos e os estados de sucesso, alerta e erro ficam acima de 4,5:1 sobre `#111B20`.

Limitações de contraste:

- `#82949C` sobre o fundo elevado `#20343C` fica em 4,12:1.
- `#E17E83` sobre a seleção `#29414A` fica em 3,85:1.
- O ANSI 8, `#52666E`, fica em 2,90:1. Ele é usado em números de linha do Delta e em pontuação do Eza. A sugestão automática do Fish usava essa cor e passou a usar `#82949C`.
- A borda `#33464D` é um elemento de separação e tem contraste de 1,77:1. O foco do split usa o verde-água, com contraste de 10,30:1.
