# 06 — Auditoria de recovery e rollback

Prioridade: P1.

Resultado: **PASS** para a recuperação das configurações de teste em ambiente isolado.

Nenhuma falha foi introduzida na sessão gráfica ativa.

## Teste principal em ambiente isolado

Ambiente: `/tmp/rice-recovery-isolated-AKCb/home`.

Configuração inicial:

```lua
-- configuração anterior
require("modules.keybinds")
```

`hyprland.lua` tinha modo `0640`. O módulo `modules/keybinds.lua` continha `-- keybinds originais`.

Hashes iniciais:

| Arquivo | SHA-256 |
|---|---|
| `hyprland.lua` | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |
| `modules/keybinds.lua` | `ddc217e2c264ac57f22eec95dfc51122c131df4bdcea9b5a64703985457a387f` |

Procedimento e resultado:

| Etapa | Resultado |
|---|---|
| `rice backup --label recovery-base` | Backup `20261220-163915-408684-recovery-base-58222d` |
| `rice install hyprland --replace-conflicts --yes` | Código 0; `hyprland.lua` virou link para `modules/hyprland/config/hyprland.lua` |
| Snapshot automático antes do deployment | `20261220-163915-971980-before-install-254b49`, integridade verificada |
| Validação da configuração implantada | `config ok` |
| `rice deployment uninstall hyprland --yes` | Código 0 |
| Hash de `hyprland.lua` após rollback | `d948455c40ae9cd14497c26c625f8b869a3807b2d5d46935c144c429197650db` |
| Hash de `modules/keybinds.lua` após rollback | `ddc217e2c264ac57f22eec95dfc51122c131df4bdcea9b5a64703985457a387f` |
| Modo após rollback | `0640` |
| Arquivos criados pelo deployment | Removidos; restaram `hyprland.lua` e `modules/` |
| Manifesto de deployment | Sem entradas gerenciadas do Hyprland |

## Testes adicionais

| Caso | Detecção | Recuperação | Resultado |
|---|---|---|---|
| Arquivo removido: `modules/keybinds.lua` | Arquivo ausente | `rice restore <backup> --yes` recriou o arquivo | PASS; hash original |
| Arquivo modificado | Conteúdo diferente | Restauração do snapshot recuperou o conteúdo e o modo | PASS |
| Link simbólico quebrado em `hyprland.lua`, apontando para `/caminho/inexistente/hyprland.lua` | Link quebrado | Restauração substituiu o link pelo arquivo regular original | PASS; modo 0640 |
| Import inexistente: `require("modules.inexistente")` | `Hyprland --verify-config` código 1: `module 'modules.inexistente' not found`. `rice config validate` código 1 | Restauração do snapshot | PASS; `config ok` |
| Configuração inválida: `this is not lua ((((` | `Hyprland --verify-config` código 1: `syntax error near 'is'`. `rice config validate` código 1 | Restauração do snapshot | PASS; `config ok` |
| Deployment interrompido | Entrada marcada `pending` no manifesto isolado. `rice deployment verify hyprland` código 1: `deployment interrompido antes da conclusão deste destino` | `rice deployment uninstall hyprland --yes` | PASS; hashes e modo originais |
| Arquivo externo modificado | Teste existente `test_external_change_and_broken_link_detection`: verificação informa WARNING e ERROR; desinstalação preserva a alteração e termina com código 5 | Preservação | PASS |
| Backup incompleto | Restauração recusada com código 1 | Nenhum destino alterado | PASS |
| Backup corrompido | Restauração recusada com código 1 | Nenhum destino alterado | PASS |
| Backup anterior contendo histórico do zsh | Histórico classificado como sensível | Restauração preservou o histórico atual e recuperou os demais arquivos | PASS |

O estado interrompido foi simulado alterando o campo `state` da entrada no manifesto do ambiente isolado, depois de uma instalação concluída. A interrupção de um processo durante a escrita não foi provocada por sinal. O manifesto é gravado como `pending` antes de cada alteração, de modo que uma interrupção posterior deixa esse registro.

Antes da correção, `rice config validate` verificava somente a configuração do Hyprland no repositório. A configuração ativa inválida não era detectada por esse comando. A validação agora também executa `Hyprland --verify-config` sobre `~/.config/hypr/hyprland.lua`, quando o arquivo existe.

## Recuperação operacional pelo TTY

Use este procedimento se o Hyprland deixar de iniciar por causa de uma configuração.

### 1. Acessar um TTY

1. Pressione `Ctrl+Alt+F3` para abrir um terminal de texto.
2. Entre com o usuário `gaab`.

A sessão gráfica atual está no terminal virtual 2, conforme `loginctl`.

### 2. Localizar o backup

```bash
cd ~/Documentos/gitHub/RICE
./rice backup --list
ls -la ~/.local/state/rice/backups/
```

O snapshot final desta auditoria, que inclui a configuração das notificações, é:

```text
20261220-165424-554589-pre-visual-final-3cc0a4
```

O snapshot inicial `20261220-164432-178350-pre-visual-baseline-27c9ba` foi criado antes da instalação da configuração do mako. Restaurá-lo devolve `~/.config/mako` ao estado ausente registrado naquele momento. Os arquivos acrescentados depois são movidos para o backup de segurança.

Os backups do terminal continuam em:

```text
~/.local/state/rice-terminal/backups/
~/.local/state/rice/terminal/backups/
~/.local/state/rice/terminal/experience/backups/
```

O instalador do terminal oferece `./modules/terminal/install.sh --restore [latest|original|DIRETÓRIO]`. A experiência do terminal oferece `rice-terminal experience rollback`.

### 3. Verificar o backup

```bash
./rice backup --verify 20261220-165424-554589-pre-visual-final-3cc0a4
./rice restore 20261220-165424-554589-pre-visual-final-3cc0a4 --dry-run
```

Se a verificação informar falha de integridade ou backup incompleto, escolha outro backup. A restauração recusa backups inválidos.

### 4. Restaurar

```bash
./rice restore 20261220-165424-554589-pre-visual-final-3cc0a4 --yes
```

A restauração cria antes um backup de segurança do estado atual. Arquivos acrescentados depois do snapshot, dentro dos diretórios salvos, são movidos para o subdiretório `displaced/` desse backup de segurança.

Para desfazer somente o deployment gerenciado pelo Core:

```bash
./rice deployment uninstall --yes
```

Arquivos gerenciados que foram modificados externamente são preservados por esse comando. Para restaurá-los mesmo assim, use `--force`; o conteúdo atual é salvo antes.

### 5. Validar

```bash
Hyprland --verify-config -c ~/.config/hypr/hyprland.lua
./rice config validate
./rice deployment verify
sha256sum ~/.config/hypr/hyprland.lua
```

O hash esperado da configuração ativa preservada nesta auditoria é `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385`.

### 6. Reverter uma restauração

```bash
./rice backup --list
./rice restore <id-do-backup-before-manual-restore> --yes
```

### 7. Retornar à sessão

Pressione `Ctrl+Alt+F2` para voltar ao terminal virtual da sessão gráfica.

Se o Hyprland tiver sido encerrado, entre novamente pela tela de login do GDM e selecione a sessão Hyprland.

## Limitações

- A recuperação não foi executada a partir de um TTY, para não interromper a sessão.
- A falha de inicialização do Hyprland não foi provocada.
- O rollback dos instaladores próprios do terminal não foi repetido sobre o ambiente ativo. O relatório anterior da experiência do terminal registra rollback em diretório pessoal temporário.
