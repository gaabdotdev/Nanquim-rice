# Experiência do shell

## Shell

O shell de login é `/usr/bin/fish`, Fish 4.0.2. Ele não foi alterado.

A integração da experiência está em `modules/terminal/shell/fish/conf.d/zz-rice-experience.fish` e é ligada a `~/.config/fish/conf.d/zz-rice-experience.fish`. O prefixo `zz` faz o arquivo ser carregado depois dos outros arquivos de `conf.d`.

Bash e Zsh continuam instalados, mas não receberam a integração Deep Atlantic, porque o shell de login é o Fish.

Sessões do Fish iniciadas antes da aplicação só carregam a nova configuração quando um novo shell é iniciado.

## Prompt

O Starship 1.22.1 usa `modules/terminal/config/starship/starship.toml`.

O prompt tem duas linhas:

```text
╭─ ~/Documentos/gitHub/RICE 󰊢 main ~16 ?17
╰─ ❯
```

À direita aparecem a duração, quando o comando leva pelo menos 2 segundos, e a hora:

```text
3s · 16:03:16
```

Quando o comando anterior falha, a segunda linha mostra o símbolo e o código:

```text
╰─ ✗ 7 ❯
```

Informações exibidas quando relevantes:

- diretório, limitado a quatro componentes, com `…/` no início quando reduzido;
- nome do diretório raiz do repositório em azul glacial;
- branch e estado do Git: modificados, adicionados, removidos, não rastreados, stash, conflitos e sincronização;
- Node.js, Python e ambiente virtual, Rust, Go, contexto do Docker e Kubernetes;
- jobs em segundo plano;
- hostname somente em sessões SSH.

O módulo `package` do Starship está desativado. O prompt não mostra o gerenciador de pacotes do Node.js.

### Prompt transitório

A integração oficial do Starship para o Fish fornece `enable_transience`. Depois da execução, o prompt anterior fica reduzido a `❯`. Se o comando falhou, fica `✗ ❯`, em vermelho.

Enter está associado a `transient_execute`.

## Histórico

O Atuin 18.6.1 usa armazenamento local em `~/.local/share/atuin/history.db`.

- `auto_sync = false`.
- `update_check = false`.
- `atuin status` informa que não há login em servidor de sincronização.
- `Ctrl+R` está associado a `_atuin_search`.
- A seta para cima mantém o comportamento do Fish, por `--disable-up-arrow`.
- `enter_accept = false`: Enter coloca o comando selecionado na linha para revisão.
- A busca permite os filtros global, diretório, sessão, workspace e host.
- `secrets_filter = true`, com filtros adicionais para comandos que contêm tokens, senhas, cabeçalhos de autorização, `sshpass` e senha do MySQL.
- Comandos executados em `~/.ssh`, `~/.gnupg`, `~/.password-store` e `/run/secrets` não são registrados.
- Não há exclusão automática do histórico. A limpeza pode ser feita com `atuin history prune`.

A captura `docs/screenshots/deep-atlantic-atuin.png` mostra duração, tempo relativo e códigos de saída.

## Autocomplete

O Fish mantém as sugestões automáticas e as completions nativas.

O Carapace 1.8.6 complementa somente `mise`, `atuin`, `hyperfine` e `rice-terminal`, e somente quando não existe arquivo de completion do Fish para o comando. A integração padrão do Carapace não é carregada, porque ela executa `complete -e` e substitui completions existentes.

A completion de `mise ` listou subcomandos como `activate`, `alias` e `cache`. A completion nativa de `git st` continuou listando `stash`, `status` e `stripspace`.

## Navegação

O Zoxide já era inicializado por `zoxide init --cmd cd fish`. A integração não o inicializa novamente. `z` e `zi` estão disponíveis.

`cproj` seleciona um projeto Git com FZF e entra no diretório.

## Abreviações

As abreviações do Fish são expandidas na linha de edição ao pressionar espaço ou Enter. Abreviações que já existiam não são substituídas.

| Abreviação | Expansão |
|---|---|
| `gst` | `git status` |
| `gco` | `git checkout` |
| `glog` | `git log --oneline --graph --decorate` |
| `gd` | `git diff` |
| `gds` | `git diff --staged` |
| `gbr` | `git branch` |
| `gsw` | `git switch` |
| `gstash` | `git stash list` |
| `dps` | `docker ps` |
| `dcu` | `docker compose up` |
| `dcd` | `docker compose down` |
| `dcl` | `docker compose logs` |
| `jl` | `just --list` |

As abreviações anteriores `gs`, `ga`, `gc`, `gp`, `ff` e as de pacman continuam definidas.

## Seletores com FZF

| Comando | Função | Resultado da seleção |
|---|---|---|
| `cproj` | Projetos Git | Entra no diretório |
| `sshpick` | Hosts SSH | Insere `kitten ssh HOST` na linha |
| `svc` | Serviços systemd; `svc --user` para serviços do usuário | Mostra o estado |
| `gb` | Branches Git | Insere `git switch` na linha |
| `gdiffpick` | Arquivos alterados | Mostra o diff |
| `gconflict` | Arquivos em conflito | Insere a abertura do arquivo no editor |
| `proc` | Processos | Mostra os detalhes |
| `dpick` | Contêineres Docker | Mostra os detalhes |
| `jpick` | Receitas do just | Insere `just RECEITA` na linha |

Comandos que alteram estado são inseridos na linha para revisão. `svc`, `proc` e `dpick` apenas mostram informações. Esc cancela a seleção.

`gconflict` foi testado em um repositório temporário com o arquivo `arquivo com espaço.txt` em conflito. A seleção inseriu `nvim 'arquivo com espaço.txt'`. O cancelamento com Esc deixou a linha vazia. O arquivo permaneceu em conflito nos dois casos.

## Mise

O mise 2026.12.14 é ativado pelos shims em `~/.local/share/mise/shims`, sem hook a cada prompt.

Configuração global em `modules/terminal/config/mise/config.toml`:

- `auto_install = false`;
- `shims.untrusted_config = "error"`;
- mensagens de status discretas;
- nenhuma versão de runtime fixada globalmente.

O template de projeto está em `modules/terminal/templates/mise/mise.toml` e não é aplicado automaticamente.

## Just e Watchexec

`modules/terminal/justfile` contém receitas para validar o Kitty, verificar o Fish, mostrar o prompt, executar benchmarks, mostrar o plano de deployment e observar arquivos somente quando `watch-validate` é chamado.

Templates:

- `modules/terminal/templates/just/justfile`
- `modules/terminal/templates/watchexec/README.md`

Nenhum observador é iniciado automaticamente.

## Títulos

`fish_title` define o título a partir do diretório:

| Contexto | Título |
|---|---|
| Diretório do RICE | `RICE` |
| Caminho com `evolveloop` | `EVOLVELOOP` |
| Caminho com `homelab` | `HOMELAB` |
| Caminho com `ai-lab` ou `ailab` | `AI LAB` |
| Diretório pessoal | `HOME` |
| Sessão SSH | nome do host |
| Outros diretórios | nome do diretório em maiúsculas |

Quando `RICE_SESSION` está definido e difere do contexto, o nome da sessão é acrescentado antes. Durante a execução de um comando diferente do próprio Fish, o nome do comando é acrescentado ao final.

## Menu de comandos

`rice`, sem subcomando, abre o menu FZF quando a entrada e a saída são terminais. Com `--json`, sem terminal interativo ou com `RICE_NO_PALETTE=1`, o comportamento anterior de mostrar a ajuda é mantido.

O menu também pode ser aberto com `rice-terminal palette`.

Categorias: Network, Media, Terminal, System Health, Development, Diagnostics, Workspaces, Sessions, Security e Notifications.

Television não foi instalado. O FZF é o mecanismo do menu.

## SSH

`~/.ssh/config` inclui `~/.config/rice-terminal/ssh/config` no final. Como o OpenSSH usa o primeiro valor encontrado, as opções específicas já definidas pelo usuário continuam prevalecendo.

Opções efetivas para `github.com`:

```text
user git
identitiesonly yes
controlmaster auto
controlpath /home/gaab/.ssh/rice-control/git@github.com:22
controlpersist 600
stricthostkeychecking ask
forwardagent no
```

O diretório `~/.ssh/rice-control` tem permissão 700. `~/.ssh/config` tem permissão 600.

O exemplo para o homelab, incluindo sessão persistente com tmux, está em `modules/terminal/config/ssh/hosts.example`. Esse arquivo não é carregado automaticamente.

Nenhuma chave privada foi copiada.
