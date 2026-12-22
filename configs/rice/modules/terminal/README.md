# RICE — módulo de terminal

Ambiente de terminal baseado no Kitty, com recursos nativos, ferramentas de linha de comando, sessões, painéis e automação por socket Unix.

O módulo inclui a infraestrutura funcional e a experiência visual Deep Atlantic, aplicada à configuração ativa do Kitty, do Fish e das ferramentas de linha de comando.

A documentação da experiência visual está em:

- `docs/visual-audit.md`
- `docs/design-system.md`
- `docs/typography.md`
- `docs/shell-experience.md`
- `docs/performance.md`
- `docs/installation.md`
- `IMPLEMENTATION-VISUAL-REPORT.md`

## Visão geral

O módulo instala a configuração funcional em `~/.config/kitty/rice/`. O arquivo `~/.config/kitty/kitty.conf` existente é preservado e recebe, no final, um bloco marcado:

```conf
# >>> rice-terminal >>>
# Configuração funcional gerenciada pelo módulo de terminal do RICE.
include rice/kitty.conf
# <<< rice-terminal <<<
```

O comando `rice-terminal` reúne painéis, sessões, acesso rápido, controle remoto, comparação de arquivos, seleção de arquivos e imagens.

## Pré-requisitos

- Debian 13 (trixie).
- Kitty 0.41.1, versão do pacote Debian `kitty` observada neste sistema.
- Bash para executar os scripts.
- Para painéis no Wayland: compositor com suporte ao protocolo wlr layer shell. O Hyprland 0.55.2 atende esse requisito.
- Para a alternativa de acesso rápido no Kitty 0.41.1: `hyprctl`.

## Instalação

A instalação foi executada na configuração ativa, incluindo a experiência Deep Atlantic. Para conferir o plano antes de instalar:

```bash
cd ~/Documentos/gitHub/RICE/modules/terminal
./install.sh --dry-run
./install.sh --list
./install.sh --validate
```

Instalação:

```bash
./install.sh
./install.sh --skip-optional
./install.sh --with-optional
```

Seleção de componentes:

```bash
./install.sh --only kitty
./install.sh --only cli
./install.sh --only visual
./install.sh --only shell
./install.sh --only kittens
./install.sh --only panels
./install.sh --only automation
./install.sh --only sessions
```

Outras opções: `--no-packages`, `--shell auto|fish|bash|zsh|all`, `--list-backups`, `--restore [latest|original|DIRETÓRIO]` e `--uninstall-optional`.

O instalador usa os pacotes oficiais do Debian e não adiciona repositórios externos. Pacotes já instalados não são atualizados. Se um comando já existe em `~/.local/bin`, esse binário é preservado.

A instalação de pacotes usa `sudo apt-get`. Se o sudo pedir senha, execute o instalador em um terminal interativo.

## Atualização

Execute novamente `./install.sh`. A segunda execução não duplica blocos nem arquivos. Arquivos gerenciados que o usuário alterou depois da instalação são preservados e informados como aviso.

## Desinstalação

```bash
./uninstall.sh --dry-run
./uninstall.sh
```

O desinstalador remove os arquivos registrados pelo módulo e os blocos marcados. Arquivos que existiam antes são restaurados a partir de `~/.local/state/rice-terminal/original/`. Arquivos modificados pelo usuário depois da instalação são mantidos. Pacotes não são removidos.

Para voltar ao estado anterior usando os backups:

```bash
./install.sh --restore original
./install.sh --list-backups
```

## Funcionalidades

| Recurso | Uso |
|---|---|
| Hints | URLs, caminhos, cópia de caminhos, abertura no editor e caminhos com número de linha |
| Seleção de arquivos | `rice-terminal choose files`, `dirs` ou `all`, com `--multi` |
| Comparação | `rice-terminal diff` e `rice-terminal diff files A B` |
| Imagens | `rice-terminal image ARQUIVO` e `kitten icat` |
| Unicode | `ctrl+shift+u`, `kitten unicode-input` |
| SSH | `kitten ssh usuario@host` |
| Atalhos | `rice-terminal shortcuts` ou `ctrl+shift+f3` |
| Painéis | `rice-terminal panel ...` |
| Sessões | `rice-terminal session ...` |
| Acesso rápido | `rice-terminal quick-access ...` |
| Controle remoto | `rice-terminal remote ...` |

### Hints

Atalhos padrão mantidos:

- `ctrl+shift+e`: abrir URL.
- `ctrl+shift+p > f`: inserir caminho no prompt.
- `ctrl+shift+p > shift+f`: abrir caminho com o programa padrão.
- `ctrl+shift+p > n`: abrir caminho com número de linha no editor padrão.
- `ctrl+shift+p > y`: abrir hyperlink.

Atalhos adicionados:

- `ctrl+shift+p > c`: copiar caminho.
- `ctrl+shift+p > e`: abrir caminho no editor, em janela sobreposta.
- `ctrl+shift+p > shift+n`: abrir caminho com número de linha no editor, em nova aba.

`rice-terminal open-file` usa Neovim quando disponível. Caso contrário, usa `$VISUAL`, `$EDITOR` ou `nano`.

### Seleção de arquivos

O `kitten choose-files` existe a partir do Kitty 0.45.0. No Kitty 0.41.1, `rice-terminal choose` usa o fzf. A pré-visualização usa eza para diretórios, `kitten icat` para imagens dentro do Kitty e bat para arquivos de texto.

No Fish e no Bash, `Ctrl+Alt+F` insere arquivos e `Ctrl+Alt+D` insere diretórios. No Zsh, `Ctrl+Alt+F` insere arquivos e `Ctrl+Alt+O` insere diretórios, porque `Ctrl+Alt+D` permanece associado a `list-choices`.

### Git

`rice-terminal diff` executa `git difftool` com `kitten diff`, definindo a ferramenta apenas para essa execução por meio de `git -c`.

A experiência Deep Atlantic acrescenta a `~/.gitconfig` um bloco marcado que inclui a configuração do Delta. A identidade do usuário e os aliases existentes permanecem. O rollback remove esse bloco.

## Comandos

```bash
rice-terminal help
rice-terminal status
rice-terminal doctor
rice-terminal features

rice-terminal panel cava
rice-terminal panel btop
rice-terminal panel monitor
rice-terminal panel shell

rice-terminal session general
rice-terminal session development
rice-terminal session homelab
rice-terminal session ai-lab
rice-terminal session media

rice-terminal quick-access
rice-terminal quick-access hide
rice-terminal quick-access show
rice-terminal quick-access run --tab -- btop

rice-terminal remote start --instance automation
rice-terminal remote ls --instance automation
rice-terminal remote stop --instance automation

rice-terminal benchmark
rice-terminal benchmark --shell
rice-terminal benchmark --plugins
rice-terminal benchmark --completion
rice-terminal doctor --performance
rice-terminal palette
rice-terminal shader list
rice-terminal recipes
rice-terminal experience status
rice-terminal experience diff
rice-terminal experience rollback --dry-run
```

A experiência Deep Atlantic é aplicada por `experience/deploy.py`. Os arquivos de configuração ficam no repositório, e os destinos em `~/.config` apontam para eles por links simbólicos. O Btop recebe uma cópia gerenciada. A instalação, a verificação e o rollback estão descritos em `docs/installation.md`.

## Sessões

| Sessão | Organização |
|---|---|
| `general` | Terminal convencional |
| `development` | Shell principal, servidor, logs, Git e testes |
| `homelab` | Monitoramento, Docker, SSH, serviços e rede |
| `ai-lab` | Orquestrador, agentes, monitoramento, logs e ferramentas de desenvolvimento |
| `media` | Estado da reprodução e CAVA |

Nenhum serviço é iniciado automaticamente. Detalhes sobre salvar e restaurar sessões estão em `examples/sessions/README.md`.

## Painéis

Os painéis executam CAVA, Btop, um monitor simples do sistema e um shell auxiliar. Eles são independentes e só abrem quando chamados. Veja `examples/panels/README.md`.

## Ferramentas CLI

Principais: Fastfetch, Btop, Eza, Bat, FZF, Zoxide, Ripgrep, FD, Tree, Tldr, JQ, YQ, CAVA, CBonsai e CMatrix.

Opcionais, somente com `--with-optional`: Git, GitHub CLI, Nala, Dust, Duf, Procs, Lazygit, Yazi e Neovim.

Nomes no Debian:

| Ferramenta | Pacote | Comando |
|---|---|---|
| Bat | `bat` | `batcat` |
| FD | `fd-find` | `fdfind` |
| Tldr | `tealdeer` | `tldr` |
| Ripgrep | `ripgrep` | `rg` |
| Dust | `du-dust` | `dust` |
| CBonsai | `cbonsai` | `/usr/games/cbonsai` |
| Neovim | `neovim` | `nvim` |

Yazi não possui candidato nos repositórios habilitados. O binário local `~/.local/bin/yazi`, quando presente, é preservado.

A experiência Deep Atlantic aplica o gradiente do CAVA definido em `config/cava/config`. A configuração anterior está guardada nos backups descritos em `docs/visual-audit.md`.

## Shell

O instalador detecta o shell de login e configura apenas a integração complementar desse shell. `--shell all` configura Fish, Bash e Zsh instalados.

- Fish: `~/.config/fish/conf.d/rice-terminal.fish` e completions complementares.
- Bash: arquivo em `~/.config/rice-terminal/bash/`, carregado por um bloco marcado em `~/.bashrc`.
- Zsh: arquivo em `~/.config/rice-terminal/zsh/`, carregado por um bloco marcado em `~/.zshrc`.

O shell padrão não é alterado. A integração oficial do Kitty é ativada por `shell_integration enabled`.

## Compatibilidade

O Kitty instalado é o 0.41.1. Recursos adicionados em versões posteriores usam alternativas descritas em `docs/compatibility.md`.

## Documentação

- `docs/architecture.md`
- `docs/security.md`
- `docs/compatibility.md`
- `docs/original-config-audit.md`
- `IMPLEMENTATION-REPORT.md`

## Referências oficiais

- https://sw.kovidgoyal.net/kitty/
- https://sw.kovidgoyal.net/kitty/kittens_intro/
- https://sw.kovidgoyal.net/kitty/kittens/panel/
- https://sw.kovidgoyal.net/kitty/kittens/quick-access-terminal/
- https://sw.kovidgoyal.net/kitty/remote-control/
- https://sw.kovidgoyal.net/kitty/sessions/
- https://sw.kovidgoyal.net/kitty/kittens/choose-files/
- https://sw.kovidgoyal.net/kitty/kittens/hints/
