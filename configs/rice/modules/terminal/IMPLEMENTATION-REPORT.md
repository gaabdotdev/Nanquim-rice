# Relatório de implementação — módulo de terminal do RICE

Data: 20 de dezembro de 2026.

## 1. Resumo executivo

O módulo em `modules/terminal/` reúne a configuração funcional do Kitty, a integração com os kittens disponíveis na versão 0.41.1, sessões, painéis, terminal de acesso rápido, controle remoto por socket Unix, integração complementar dos shells, manifestos de ferramentas, instalador e desinstalador.

A instalação completa não foi executada na configuração ativa. A instalação e a desinstalação foram executadas em diretórios pessoais temporários.

A configuração ativa do Kitty, `theme.conf`, a configuração do CAVA, os arquivos dos shells, `~/.gitconfig` e os arquivos do Hyprland mantiveram os checksums registrados antes da implementação.

Os arquivos visuais existentes no módulo também mantiveram seus checksums.

## 2. Arquivos criados e modificados

### Criados

- `uninstall.sh`
- `IMPLEMENTATION-REPORT.md`
- `bin/rice-terminal`
- `kitty/rice/kitty.conf`
- `kitty/rice/modules/functionality.conf`
- `kitty/rice/modules/shell-integration.conf`
- `kitty/rice/modules/keybinds.conf`
- `kitty/rice/modules/sessions.conf`
- `kitty/profiles/remote-control.conf`
- `kitty/quick-access-terminal.conf`
- `kitty/sessions/general.conf`
- `kitty/sessions/development.conf`
- `kitty/sessions/homelab.conf`
- `kitty/sessions/ai-lab.conf`
- `scripts/panel/cava.sh`, `btop.sh`, `monitor.sh`, `shell.sh`
- `scripts/automation/kitty-rc.sh`, `quick-access.sh`, `session.sh`
- `scripts/utilities/choose-files.sh`, `git-kitty-diff.sh`, `graphics-test.sh`, `session-from-ls.py`, `system-monitor.sh`
- `examples/hyprland/quick-access.lua`, `examples/hyprland/README.md`
- `examples/panels/README.md`
- `examples/remote-control/README.md`
- `examples/sessions/README.md`
- `manifests/core.txt`, `manifests/visual-cli.txt`, `manifests/optional.txt`
- `docs/architecture.md`, `docs/security.md`, `docs/compatibility.md`, `docs/original-config-audit.md`
- `tests/fixtures/opaque.png`, `tests/fixtures/transparent.png`
- `README.md`

### Modificados

- `install.sh`: novas opções `--only kittens`, `--only panels`, `--only automation` e `--only sessions`; instalação da configuração funcional em `~/.config/kitty/rice/`; bloco marcado no `kitty.conf` existente; cópia do dispatcher; registro dos arquivos instalados; preservação da configuração do CAVA; leitura dos manifestos; validação pelo interpretador do Kitty.
- `shell/fish/conf.d/rice-terminal.fish`, `shell/bash/rice-terminal.bash`, `shell/zsh/rice-terminal.zsh`: seleção de arquivos inserida no prompt e comando de comparação com o Git.

### Preservados sem alteração

- `kitty/kitty.conf`
- `kitty/modules/appearance.conf`, `behavior.conf`, `colors.conf`, `fonts.conf`, `keybinds.conf`, `shell-integration.conf`
- `assets/palette.conf`
- `cava/config`
- `scripts/validate-kitty.py`

## 3. Funcionalidades implementadas

- Configuração funcional complementar, carregada por um bloco marcado no fim do `kitty.conf` do usuário.
- Atalhos de splits, hints para copiar caminhos e abrir arquivos no editor, e lista de atalhos em `ctrl+shift+f3`.
- Seleção de arquivos, diretórios e múltiplos itens com fzf, com inserção no prompt do Fish, Bash e Zsh.
- Comparação de arquivos com `kitten diff` e integração com `git difftool` sem alterar a configuração do Git.
- Exibição de imagens com `kitten icat`.
- Quatro sessões: general, development, homelab e ai-lab.
- Salvamento de sessão a partir de `kitten @ ls`.
- Quatro painéis independentes: CAVA, Btop, monitor do sistema e shell auxiliar.
- Terminal de acesso rápido com exibição, ocultação, alternância e execução de comandos na instância existente.
- Controle remoto de instâncias próprias: abas, splits, janelas, comandos, consultas, títulos, conteúdo, envio de texto, layout e sessões.
- Instalador idempotente com dry-run, backups, logs, validação e restauração.
- Desinstalador que preserva arquivos modificados posteriormente pelo usuário.

## 4. Ferramentas incluídas

| Ferramenta | Pacote Debian | Estado observado |
|---|---|---|
| Fastfetch | `fastfetch` | instalado |
| Btop | `btop` | instalado |
| Eza | `eza` | instalado |
| Bat | `bat` | instalado, comando `batcat`; `bat` local presente |
| FZF | `fzf` | instalado |
| Zoxide | `zoxide` | instalado |
| Ripgrep | `ripgrep` | comando `rg` local presente |
| FD | `fd-find` | instalado, comando `fdfind`; `fd` local presente |
| Tree | `tree` | instalado |
| Tldr | `tealdeer` | disponível para instalação |
| JQ | `jq` | instalado |
| YQ | `yq` | instalado |
| CAVA | `cava` | instalado |
| CBonsai | `cbonsai` | instalado em `/usr/games/cbonsai` |
| CMatrix | `cmatrix` | instalado |

Opcionais: Git, GitHub CLI, Nala, Dust, Duf, Procs, Lazygit, Yazi e Neovim. Yazi e Neovim já existem como binários locais em `~/.local/bin`, e o instalador os preserva.

Nenhum pacote foi instalado durante esta implementação.

## 5. Recursos nativos do Kitty aproveitados

- `kitten @`
- `kitten hints`
- `kitten icat`
- `kitten diff`
- `kitten unicode-input`
- `kitten ssh`
- `kitty +kitten panel`
- `kitty --session`
- `kitty --single-instance` e `--instance-group`
- `shell_integration enabled`
- shell de comandos do Kitty em `ctrl+shift+escape`

Recursos ausentes na versão 0.41.1 e respectivas alternativas:

| Recurso | Desde | Alternativa |
|---|---|---|
| `kitten quick-access-terminal` | 0.42.0 | `rice-terminal quick-access` |
| `save_as_session` | 0.43.0 | `rice-terminal session save` |
| `kitten choose-files` | 0.45.0 | `rice-terminal choose` com fzf |
| Paleta nativa de comandos | 0.46.0 | `rice-terminal shortcuts` |
| `kitten dnd` | 0.47.0 | arrastar arquivos para a janela do Kitty |

## 6. Compatibilidade com a versão instalada

Kitty 0.41.1, pacote Debian `0.41.1-2+deb13u1`, em Debian 13.5.

O painel está disponível por `kitty +kitten panel`. `kitten panel` não é reconhecido como subcomando nesta instalação.

As quatro sessões foram analisadas pelo analisador de sessões do Kitty 0.41.1 e abertas em janelas reais.

Os painéis usam o protocolo wlr layer shell e apareceram nas camadas do Hyprland 0.55.2.

## 7. Decisões de segurança

- O controle remoto global continua desabilitado: a configuração funcional não altera `allow_remote_control`.
- O perfil separado `kitty/profiles/remote-control.conf` define `allow_remote_control socket-only` apenas para instâncias iniciadas explicitamente.
- A comunicação usa sockets Unix em `$XDG_RUNTIME_DIR/rice-terminal/`.
- O diretório dos sockets usa permissão 700 e os sockets criados pelos scripts usam permissão 600.
- Endereços TCP são recusados.
- A limpeza de sockets obsoletos fica restrita ao diretório gerenciado e aos sockets do usuário.
- Comandos remotos que alteram aparência são recusados pelo wrapper.
- Processos do mesmo usuário que tenham acesso ao socket podem controlar a instância correspondente. Esse risco está descrito em `docs/security.md`.

## 8. Testes executados e resultados

### Testado funcionalmente

| Teste | Resultado |
|---|---|
| `bash -n` em `install.sh`, `uninstall.sh`, `bin/rice-terminal` e scripts Bash | passou |
| `zsh -n` e `fish --no-execute` | passou |
| `./install.sh --validate` | passou; configurações e sessões aceitas pelo Kitty |
| `./install.sh --help`, `--list`, `--dry-run`, `--skip-optional` | passaram |
| `--only` com kitty, cli, visual, shell, kittens, panels, automation e sessions | código de saída 0 em dry-run |
| `--only` inválido e comando desconhecido do dispatcher | recusados com mensagem de erro |
| Instalação simulada em HOME temporário com cópia da configuração atual | concluída |
| Segunda execução da instalação simulada | nenhum arquivo alterado |
| Valores visuais da configuração combinada na simulação | iguais aos valores de referência |
| Controle remoto global na configuração combinada | `allow_remote_control = no` |
| Desinstalação simulada | `kitty.conf`, `.bashrc` e `.zshrc` restaurados com o conteúdo original |
| Arquivo de sessão alterado depois da instalação simulada | preservado pela desinstalação |
| Instalação sem `kitty.conf` | criou configuração mínima com o bloco marcado; desinstalação removeu o arquivo criado |
| CAVA sem configuração anterior | criou somente `[input]` com `method = pipewire` e `source = auto`; o CAVA executou com esse arquivo |
| Configuração existente do CAVA na simulação | preservada |
| Controle remoto: iniciar, listar, criar aba, split e janela, alterar títulos, enviar texto, capturar texto, consultar processos, executar comando e alterar layout | executado em instância isolada |
| Alteração de título de janela e de aba com `--match 'title:Split remoto'` e `--match 'title:Titulo alterado'` | executada depois da correção que coloca entre aspas os valores de correspondência com espaços; os títulos resultantes foram conferidos por `kitten @ ls` |
| Envio e captura de texto com `--match 'title:Aba remota'` | o texto `echo texto-enviado` apareceu na captura da janela |
| `rice-terminal remote run` | a saída `comando-executado` foi encontrada na janela criada |
| `rice-terminal remote session general` | informou que `goto_session` existe a partir do Kitty 0.43.0 e abriu a sessão general em uma nova janela |
| Socket da instância remota | permissão 600, diretório 700 |
| Pedido de controle remoto pelo dispositivo de terminal, sem `KITTY_LISTEN_ON` | recusado com `Remote control is allowed over a socket only` |
| Comando remoto `set-colors` e endereço TCP | recusados |
| `rice-terminal session save` | gerou arquivo aceito pelo analisador de sessões |
| Sessões general, development, homelab e ai-lab | analisadas pelo analisador de sessões do Kitty e abertas como janelas com as classes `rice-session-general`, `rice-session-development`, `rice-session-homelab` e `rice-session-ai-lab` |
| Painéis cava, btop, monitor e shell | abertos e listados em `hyprctl layers`; processos conferidos pelo socket de cada painel |
| Segunda abertura do painel cava | informou que o painel já estava em execução |
| Encerramento dos painéis | processos e camadas removidos |
| Acesso rápido: iniciar, ocultar, exibir, alternar e executar comando em nova aba | executado; ocultação moveu a janela para `special:rice-quick-access` |
| Segunda exibição do acesso rápido | manteve uma única instância |
| `kitten diff` com dois arquivos e `rice-terminal diff` em repositório Git temporário | janelas de comparação abertas |
| `~/.gitconfig` após o teste de diff | checksum inalterado |
| Seleção de arquivo com fzf em pseudoterminal | retornou o caminho `arquivo com espaco.txt` |
| Seleção de diretório com fzf em pseudoterminal | retornou o caminho do diretório `subdir/` |
| Seleção com `--multi` em pseudoterminal | o comando terminou com código 0 e retornou um caminho; a saída observada continha um único caminho, então a seleção de mais de um item não foi confirmada |
| Cancelamento da seleção | código de saída 0 e nenhum caminho retornado |
| `rice-terminal panel cava --dry-run` | mostrou o comando de `kitty +kitten panel` sem iniciar o painel |
| Acesso rápido: `rice-terminal quick-access run --tab -- sh -c 'echo comando-no-acesso-rapido; sleep 30'` | criou uma segunda janela, cujo processo em primeiro plano continha esse comando |
| `rice-terminal open-file` com `+LINHA`, `path=` e `line=` | argumentos entregues ao editor de teste |
| Protocolo gráfico dentro de uma janela do Kitty | `kitten icat --detect-support` respondeu `memory`; imagens opaca e transparente e placeholder Unicode foram enviados ao terminal |
| Atalhos funcionais carregados com a configuração do usuário | mapeamentos de hints, splits e `ctrl+shift+f3` presentes |
| Atalhos de seleção nos shells | presentes no Fish, Bash e Zsh; `Ctrl+Alt+D` do Zsh permaneceu `list-choices` |
| Checksums da configuração ativa e dos arquivos visuais do módulo | inalterados |

### Validado estaticamente

- Sintaxe dos scripts.
- Referências do dispatcher a sessões, perfil e utilitários existentes.
- Includes da configuração funcional.
- Permissões dos scripts executáveis.

### Simulado

- Instalação, repetição da instalação e desinstalação em diretórios `HOME` temporários, com `--no-packages`.

### Não testado

- Instalação de pacotes pelo APT: a instalação completa na máquina ativa estava fora do escopo, e o sudo exige senha.
- ShellCheck: não está instalado.
- Seleção interativa pelo teclado dentro do kitten hints.
- Uso dos kittens indisponíveis na versão 0.41.1: quick-access-terminal, choose-files e dnd.
- Paleta nativa de comandos, disponível a partir do Kitty 0.46.0.
- Integração com gerenciadores de arquivos que usam o protocolo gráfico, como o Yazi, não foi executada.
- A aparência das imagens exibidas não foi conferida por captura de tela. A detecção de suporte e a emissão dos placeholders Unicode foram observadas na saída.

## 9. Limitações

- O Kitty 0.41.1 não possui quick-access-terminal, choose-files, dnd, paleta nativa de comandos nem `save_as_session`.
- A alternativa de acesso rápido depende do Hyprland para ocultar e exibir a janela.
- A sessão salva por `rice-terminal session save` não registra a posição exata dos splits.
- `rice-terminal remote session` abre a sessão em uma nova janela no Kitty 0.41.1, porque a troca de sessão dentro da instância existe a partir da versão 0.43.0.
- O Btop informou que o terminal era pequeno demais nas janelas divididas das sessões homelab e ai-lab durante o teste, quando várias janelas do Kitty dividiam a tela.
- O socket de cada painel recebe o sufixo do PID, porque `listen_on` definido por opção de configuração recebe esse sufixo no Kitty 0.41.1.
- `tldr` não está instalado. O instalador o inclui pelo pacote `tealdeer`.
- O Debian oferece a atualização de pacote `0.41.1-2+deb13u2` para o Kitty instalado `0.41.1-2+deb13u1`. A versão principal continua 0.41.1, e o instalador não atualiza pacotes já instalados.
- A normalização das expressões de `--match` coloca entre aspas valores com espaços em expressões como `title:Split remoto`. Uma expressão entre parênteses que contenha espaços, como `(title:Split remoto)`, é enviada sem alteração.
- A seleção múltipla com `rice-terminal choose files --multi` passa `--multi` ao fzf. No teste em pseudoterminal, a saída continha um único caminho.
- O arquivo gerado por `rice-terminal session save` registra o comando observado em primeiro plano. No teste, uma janela iniciada com `sh -c 'printf ...; exec sleep 300'` foi salva como `launch --title sh sleep 300`.
- As janelas de comparação do `kitten diff` precisam de um terminal controlador. Fora de um terminal, o comando respondeu `Error: open /dev/tty: no such device or address`. Dentro de uma janela do Kitty, a comparação de dois arquivos e a comparação pelo `git difftool` abriram as janelas correspondentes.

## 10. Comandos para instalação posterior

```bash
cd ~/Documentos/gitHub/RICE/modules/terminal
./install.sh --dry-run
./install.sh --validate
./install.sh
rice-terminal doctor
rice-terminal status
```

Desinstalação:

```bash
./uninstall.sh --dry-run
./uninstall.sh
```
