# Instalação da experiência Deep Atlantic

A fonte das configurações é `modules/terminal/`. Os destinos em `~/.config` recebem links simbólicos para o repositório. O Btop é instalado como cópia gerenciada, porque ele reescreve o próprio arquivo de configuração ao sair.

## Instalação

```bash
cd ~/Documentos/gitHub/RICE/modules/terminal
./install.sh --dry-run
./install.sh
```

O instalador aplica a configuração funcional e, quando Kitty e shell estão selecionados, executa o deployment da experiência.

Deployment separado:

```bash
bash modules/terminal/experience/deploy.sh --dry-run
bash modules/terminal/experience/deploy.sh
rice-terminal experience status
rice-terminal experience diff
rice-terminal experience verify
```

`modules/terminal/experience/deploy.sh` não tem bit de execução. Execute-o com `bash`. A receita `just deploy-plan` também o executa com `bash`.

## Destinos

| Origem em `modules/terminal/` | Destino | Forma |
|---|---|---|
| `kitty/deep-atlantic/` | `~/.config/kitty/rice/deep-atlantic` | link |
| `kitty/sessions/media.conf` | `~/.config/kitty/rice/sessions/media.conf` | link |
| `assets/deep-atlantic/` | `~/.config/rice-terminal/deep-atlantic` | link |
| `config/starship/starship.toml` | `~/.config/starship/starship.toml` | link |
| `config/atuin/config.toml` | `~/.config/atuin/config.toml` | link |
| `config/atuin/themes/deep-atlantic.toml` | `~/.config/atuin/themes/deep-atlantic.toml` | link |
| `config/fzf/config` | `~/.config/fzf/config` | link |
| `config/mise/config.toml` | `~/.config/mise/config.toml` | link |
| `config/carapace/config.yaml` | `~/.config/carapace/config.yaml` | link |
| `config/btop/btop.conf` | `~/.config/btop/btop.conf` | cópia |
| `config/btop/themes/deep-atlantic.theme` | `~/.config/btop/themes/deep-atlantic.theme` | link |
| `config/cava/config` | `~/.config/cava/config` | link |
| `config/fastfetch/config.jsonc` | `~/.config/fastfetch/config.jsonc` | link |
| `config/bat/config` | `~/.config/bat/config` | link |
| `config/eza/theme.yml` | `~/.config/eza/theme.yml` | link |
| `config/delta/deep-atlantic.gitconfig` | `~/.config/rice-terminal/git/deep-atlantic.gitconfig` | link |
| `config/ssh/config` | `~/.config/rice-terminal/ssh/config` | link |
| `config/ssh/hosts.example` | `~/.config/rice-terminal/ssh/hosts.example` | link |
| `shell/common/abbreviations.conf` | `~/.config/rice-terminal/abbreviations.conf` | link |
| `shell/fish/conf.d/zz-rice-experience.fish` | `~/.config/fish/conf.d/zz-rice-experience.fish` | link |
| `shell/fish/completions/rice-carapace.fish` | `~/.config/fish/completions/rice-carapace.fish` | link |
| `scripts/pickers/command-palette.sh` | `~/.config/rice-terminal/command-palette.sh` | link |
| `scripts/benchmarks/benchmark.sh` | `~/.config/rice-terminal/benchmark.sh` | link |
| `shell/fish/functions/*.fish` | `~/.config/fish/functions/` | links |

Blocos marcados com `# >>> rice-deep-atlantic >>>` e `# <<< rice-deep-atlantic <<<`:

- `~/.config/kitty/kitty.conf`, com `include rice/deep-atlantic/kitty.conf`;
- `~/.gitconfig`, com include da configuração do Delta;
- `~/.ssh/config`, com include da configuração SSH.

O manifesto fica em `~/.local/state/rice/terminal/experience/manifest.json`.

## Verificação e conflitos

```bash
rice-terminal experience verify
rice-terminal experience diff
```

Uma nova execução do deployment não altera arquivos que já estão no estado esperado.

Se um destino gerenciado foi substituído depois da instalação, o deployment e o rollback informam que ele foi preservado.

Como os destinos são links para o repositório, editar o conteúdo por meio do link altera o arquivo do repositório. Para substituir uma configuração pessoal, troque o link por um arquivo próprio.

## Rollback

```bash
rice-terminal experience rollback --dry-run
rice-terminal experience rollback
```

O rollback restaura os arquivos que existiam antes e remove os arquivos criados pela experiência. Arquivos substituídos pelo usuário depois da instalação são preservados.

`./uninstall.sh` executa o rollback da experiência antes de remover a configuração funcional.

Backups anteriores:

- `~/.local/state/rice/terminal/backups/pre-deep-atlantic-20261220-154008`
- `~/.local/state/rice/terminal/backups/before-apply-20261220-154907`
- `~/.local/state/rice/terminal/experience/original/`

## Ferramentas

O sudo deste sistema pede senha. Os pacotes do Debian foram baixados e extraídos em `~/.local/opt/rice-terminal/bin/`, com links em `~/.local/bin/`. Nenhum repositório externo foi adicionado ao APT.

| Ferramenta | Versão | Origem | SHA-256 do binário instalado |
|---|---|---|---|
| Atuin | 18.6.1-1+b1 | Debian trixie, `atuin` | `c651b1dade41403541ddeb0a2ab73a038a52f1bc832bef05663542133fd2b845` |
| Delta | 0.18.2-4+b1 | Debian trixie, `git-delta` | `0bc3b7dc00b2a9d2d7c5d79a48ee0b23432d40fcfc49f045006fe97cd77aa744` |
| Hyperfine | 1.19.0-1+b3 | Debian trixie, `hyperfine` | `0e357378ba4c9acb628a9d1ce9053e53e9ddfc542a7d4bb4d32a7445c465f218` |
| Just | 1.40.0-1+b1 | Debian trixie, `just` | `21cb6ce1ee17471ceca4862e5097feef1c599e9084a9d7e60e3795eb845a15e9` |
| Carapace | 1.8.6 | arquivo oficial `carapace-bin_1.8.6_linux_amd64.tar.gz` | `1392b5849d7bb432c624cd4616151f5db243b4fdeb2a1253262ae2dff8f4f65c` |
| mise | 2026.12.14 | arquivo oficial `mise-v2026.12.14-linux-x64.tar.gz` | `84f22ab67d913ff12e98d6275c0a5aa4d11bcfa6cd2e55deda364982575c336a` |
| Watchexec | 2.9.1 | arquivo oficial `watchexec-2.9.1-x86_64-unknown-linux-gnu.tar.xz` | `cc33a771f68875e6d79208d96f9d8c103258192b7ba17993f383b9bb51f7c975` |

Os arquivos de Carapace, mise e Watchexec foram comparados com as listas de checksum publicadas junto às versões. As três comparações retornaram `SUCESSO`. A assinatura `mise-SHASUMS256.txt.minisig` não foi verificada, porque `minisign` não está instalado.

O registro dos binários está em `~/.local/opt/rice-terminal/installed-tools.tsv`.

Instalação alternativa pelo APT, em um terminal interativo com sudo:

```bash
sudo apt-get install atuin git-delta hyperfine just
```

Já estavam instalados: Kitty 0.41.1, Fish 4.0.2, Starship 1.22.1, FZF 0.60, Zoxide 0.9.7, Btop 1.3.2, CAVA, Fastfetch 2.40.4, Eza e Bat 0.25.0.

Television e Navi não foram instalados.

## Fonte

IosevkaTerm Nerd Font, do Nerd Fonts 3.5.1, está em `~/.local/share/fonts/IosevkaTermNerdFont/`. Detalhes em `docs/typography.md`.

## Recarregar

Depois de alterar a configuração do Kitty, recarregue-a com `Ctrl+Shift+F5` ou envie `SIGUSR1` ao processo do Kitty.

A configuração do Fish é lida quando o shell inicia. Abra uma nova janela ou inicie um novo Fish para carregar alterações da integração.
