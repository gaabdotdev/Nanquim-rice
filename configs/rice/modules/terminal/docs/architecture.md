# Arquitetura do módulo de terminal

## Organização

```text
modules/terminal/
├── install.sh
├── uninstall.sh
├── README.md
├── IMPLEMENTATION-REPORT.md
├── bin/rice-terminal
├── kitty/
│   ├── kitty.conf                 configuração visual anterior do módulo, preservada e não instalada
│   ├── quick-access-terminal.conf
│   ├── modules/                   módulos visuais e funcionais anteriores, preservados
│   ├── rice/
│   │   ├── kitty.conf             entrada da configuração funcional instalada
│   │   └── modules/
│   │       ├── functionality.conf
│   │       ├── shell-integration.conf
│   │       ├── keybinds.conf
│   │       └── sessions.conf
│   ├── profiles/remote-control.conf
│   └── sessions/
├── shell/{bash,zsh,fish}/
├── cava/config                    configuração anterior do módulo, preservada e não instalada
├── assets/palette.conf            paleta anterior do módulo, preservada e não instalada
├── scripts/{panel,automation,utilities}/
├── examples/{remote-control,panels,sessions,hyprland}/
├── manifests/{core.txt,visual-cli.txt,optional.txt}
├── tests/fixtures/
└── docs/
```

A estrutura solicitada colocava os módulos funcionais em `kitty/modules/`. Esse diretório já contém os arquivos visuais da etapa anterior: `fonts.conf`, `colors.conf`, `appearance.conf`, além de `behavior.conf`, `keybinds.conf` e `shell-integration.conf`. Para manter esses arquivos intactos, os módulos funcionais novos ficam em `kitty/rice/modules/`, que corresponde ao diretório instalado `~/.config/kitty/rice/modules/`.

`bin/rice-terminal` foi acrescentado como ponto de entrada da interface de comandos.

## Instalação

O instalador copia:

| Origem | Destino |
|---|---|
| `kitty/rice/` | `~/.config/kitty/rice/` |
| `kitty/sessions/` | `~/.config/kitty/rice/sessions/` |
| `kitty/profiles/remote-control.conf` | `~/.config/kitty/rice/profiles/remote-control.conf` |
| `kitty/quick-access-terminal.conf` | `~/.config/kitty/rice/quick-access-terminal.conf` |
| `bin/`, `scripts/`, sessões, perfil e fixtures | `~/.local/share/rice-terminal/` |
| link para o dispatcher | `~/.local/bin/rice-terminal` |
| integração do shell detectado | arquivos complementares do Fish, Bash ou Zsh |

O `kitty.conf` do usuário recebe somente o bloco marcado que inclui `rice/kitty.conf`.

Os arquivos instalados são registrados em `~/.local/state/rice-terminal/installed-files.tsv`, com o checksum do conteúdo gravado. O desinstalador compara esse checksum com o arquivo atual antes de remover ou restaurar.

Backups ficam em `~/.local/state/rice-terminal/backups/`. O estado anterior à primeira alteração fica em `~/.local/state/rice-terminal/original/`.

## Dispatcher

`rice-terminal` localiza os arquivos do módulo pelo link simbólico, por `RICE_TERMINAL_HOME` ou pela cópia em `~/.local/share/rice-terminal`.

Grupos de comandos:

- `status`, `doctor`, `features`, `shortcuts`
- `panel`
- `session`
- `quick-access`
- `remote`
- `diff`, `choose`, `open-file`, `image`

Os scripts em `scripts/panel/` e `scripts/automation/` chamam o dispatcher.

## Fluxos

### Painéis

`rice-terminal panel NOME` executa `kitty +kitten panel` com a classe `rice-panel-NOME`, a configuração do usuário e o perfil de controle remoto. O PID fica em `~/.local/state/rice-terminal/panels/NOME.pid`. Uma segunda chamada não abre outro painel com o mesmo nome.

### Sessões

`rice-terminal session NOME` executa `kitty --config ~/.config/kitty/kitty.conf --session ARQUIVO`.

### Acesso rápido

No Kitty 0.41.1, uma instância com `--single-instance --instance-group rice-quick-access` e classe `rice-quick-access` é movida entre a área de trabalho atual e `special:rice-quick-access` pelo dispatcher Lua do Hyprland.

A partir do Kitty 0.42.0, as ações de alternar, exibir e ocultar chamam `kitten quick-access-terminal`.

### Controle remoto

Instâncias iniciadas por `rice-terminal remote start` carregam a configuração do usuário e `profiles/remote-control.conf`, com `--listen-on unix:$XDG_RUNTIME_DIR/rice-terminal/NOME.sock`.

## Integrações futuras

A interface `rice-terminal` pode ser chamada por atalhos do Hyprland, pela Dynamic Island, por serviços locais, por monitoramento do homelab, pelo Docker, pelo EvolveLoop e por agentes de IA. Esses sistemas não fazem parte desta implementação.

Exemplos de chamadas estão em `examples/`.
