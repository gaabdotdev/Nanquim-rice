# 01 — Auditoria de backup e restauração

Prioridade: P0.

Resultado: **PASS**, com restauração comprovada em ambiente isolado.

## Estado inicial

Antes desta auditoria:

- `rice backup --list` informava `0 backup(s)`.
- O diretório `~/.local/state/rice/backups/` não existia.
- `rice backup` salvava apenas destinos presentes no manifesto do Core e destinos declarados pelos módulos. O manifesto do Core continha somente `~/.local/bin/rice`.
- O módulo de terminal declara `deploy: []` e usa instaladores próprios. As configurações do Kitty, Fish, Starship, Atuin, FZF, mise, Carapace e demais ferramentas do terminal ficavam fora do backup do Core.
- O manifesto de backup não registrava estado de conclusão, lista de arquivos ignorados, relatório da operação nem arquivo `SHA256SUMS`.
- A restauração por identificador não verificava a integridade do conteúdo armazenado.
- A restauração por identificador ignorava itens registrados como ausentes. Arquivos criados depois do backup permaneciam.
- `restore_item` recusava restaurar quando o destino era um diretório.
- Havia backups separados do terminal em `~/.local/state/rice-terminal/backups/`, `~/.local/state/rice/terminal/backups/` e `~/.local/state/rice/terminal/experience/backups/`, além de backups antigos em `~/.rice-backups/`. Esses backups foram preservados.

Alguns diretórios de backups anteriores têm modo `0775`:

| Diretório | Modo |
|---|---|
| `~/.local/state/rice/terminal/experience/backups` | 0775 |
| `~/.local/state/rice/terminal/experience/original` | 0775 |
| `~/.local/state/rice/terminal/backups/before-apply-20261220-154907` | 0775 |
| `~/.local/state/rice/terminal/backups/btop-normalized-20261220-155950` | 0775 |
| `~/.rice-backups` | 0775 |

Os diretórios superiores `~/.local/state/rice` e `~/.local/state/rice-terminal` têm modo `0700`, o que restringe o acesso de outros usuários a esses backups. Os modos anteriores não foram alterados.

## Implementação atual

`rice backup` cria um snapshot do ambiente em `~/.local/state/rice/backups/<id>`.

Cada backup do formato 2 contém:

| Elemento | Implementação |
|---|---|
| Identificação única | Horário com microssegundos, rótulo e sufixo aleatório |
| Timestamp | `created_at` com fuso horário e `completed_at` |
| Manifesto | `manifest.json`, modo `0600` |
| Integridade | `SHA256SUMS` cobre o manifesto, os relatórios e o conteúdo armazenado; cada item registra `stored_sha256` |
| Estado | `in_progress` durante a criação; `complete` ou `failed` ao final |
| Arquivos incluídos | Lista `included` |
| Arquivos ignorados | Lista `ignored`, com caminho e motivo |
| Erros | Lista `errors` |
| Relatório | `report.json` e `report.txt` |
| Permissões | Diretório do backup `0700`; arquivos de controle `0600`; conteúdo copiado com `shutil.copy2`, que preserva modo e horários |
| Propriedade | UID e GID registrados no manifesto e reaplicados na restauração quando permitido |
| Links simbólicos | Copiados como links, inclusive links quebrados; o destino do link é registrado |
| Retenção | `preserve-all`; nenhum backup anterior é apagado |
| Versionamento | `format_version: 2`; backups legados sem esse campo continuam aceitos pela verificação quando o conteúdo armazenado confere |

### Conteúdo incluído

O snapshot inclui, quando existem:

- `~/.config/hypr`, incluindo a configuração ativa, os módulos, os scripts e as configurações de hypridle e hyprlock.
- `~/.config/kitty`.
- `~/.config/fish`, `~/.config/zsh`, `~/.zshrc`, `~/.bashrc`, `~/.bash_profile` e `~/.profile`.
- Starship, Atuin, FZF, mise, Carapace, Zoxide, Btop, CAVA, Fastfetch, Bat e Eza em `~/.config`.
- `~/.config/rice` e `~/.config/rice-terminal`.
- `~/.config/mako`.
- `~/.config/xdg-desktop-portal`.
- `~/.config/systemd/user`.
- Configurações de usuário de PipeWire, WirePlumber e PulseAudio.
- `~/.gitconfig` e `~/.ssh/config`, que contêm blocos gerenciados pelo terminal.
- `~/.local/bin/rice`, `~/.local/bin/rice-terminal` e `~/.local/share/rice-terminal`.
- Manifestos de deployment do Core, do instalador do terminal e da experiência do terminal.
- Destinos declarados pelos módulos e destinos registrados pelos instaladores do terminal.
- Destinos declarados que estão ausentes, registrados como `absent`, para que a restauração possa desfazer uma criação posterior.

### Conteúdo excluído

| Exclusão | Motivo |
|---|---|
| Chaves privadas em `~/.ssh`, `authorized_keys` e `known_hosts` | Credenciais e dados de acesso |
| `~/.config/pulse/cookie` | Credencial do servidor de áudio |
| Histórico e chave do Atuin em `~/.local/share/atuin` | Histórico sensível e chave |
| `~/.local/share/zoxide/db.zo` | Histórico de diretórios |
| Histórico do Fish em `~/.local/share/fish` | Histórico sensível |
| `~/.config/zsh/zhistory`, definido como `HISTFILE` em `~/.zshrc` | Histórico sensível |
| `~/.config/zsh/zcompdump` e `zcompdump.zwc` | Cache |
| `~/.cache` | Cache descartável |
| Diretórios de backup | Evita cópia recursiva |
| Arquivos cujo nome indica token, senha, segredo ou credencial | Segredos |
| Sockets e filas | Arquivos temporários |

A restauração recusa destinos fora do diretório pessoal, destinos dentro do diretório de backups e destinos classificados como sensíveis.

### Backup antes do deployment

Quando o plano de deployment contém alterações, `engine.apply` cria e verifica um snapshot do ambiente antes de modificar qualquer destino. Se o snapshot falhar ou não passar na verificação, o deployment é interrompido.

O instalador delegado do terminal também recebe um snapshot anterior quando é executado por `rice install terminal`.

O manifesto de deployment registra cada destino como `pending` antes da alteração e como `applied` depois dela. O manifesto é gravado após cada etapa.

## Snapshot do ambiente ativo

Comando:

```bash
rice backup --label pre-visual-baseline
rice backup --verify 20261220-164432-178350-pre-visual-baseline-27c9ba
rice restore 20261220-164432-178350-pre-visual-baseline-27c9ba --dry-run
```

Resultado:

| Verificação | Resultado |
|---|---|
| Diretório | `~/.local/state/rice/backups/20261220-164432-178350-pre-visual-baseline-27c9ba` |
| Estado | `complete` |
| Itens | 191: 91 arquivos, 49 diretórios, 41 links simbólicos e 10 ausências |
| Ignorados | 9 |
| Erros | 0 |
| Integridade | `Backup íntegro` |
| Restauração simulada | Código 0; integridade verificada; nenhum destino alterado |
| Modo do diretório | 0700 |
| Tamanho | 916K |
| Comparação com os arquivos ativos | Nenhum arquivo ou link armazenado divergiu do original no momento da conferência |
| Nomes sensíveis armazenados | Nenhum |

O snapshot contém `~/.config/hypr/hyprland.lua` com SHA-256 `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385` e modo `0664`, além de Kitty, Fish, shells, ferramentas do terminal, configuração de portais, unidades de usuário e manifestos de deployment.

A restauração real desse snapshot não foi executada sobre o ambiente ativo. A restauração real foi executada em diretórios pessoais temporários.

## Teste real de restauração isolada

Ambiente: `/tmp/rice-backup-isolated-iDH7/home`, com `HOME` e diretórios XDG apontando para esse local.

Procedimento:

1. Foram criados `hyprland.lua` com modo `0640`, um módulo de atalhos, `kitty.conf`, um link válido, um link quebrado, `~/.ssh/config`, uma chave privada de teste e um cookie de teste do PulseAudio.
2. `rice backup --label isolated` criou o backup `20261220-163854-448320-isolated-dc6143`, com 48 itens e integridade verificada.
3. `hyprland.lua` foi modificado e recebeu modo `0777`.
4. O módulo de atalhos foi removido.
5. O link válido foi trocado por outro destino.
6. O link quebrado foi removido.
7. Um arquivo novo foi criado em `~/.config/kitty`.
8. `~/.ssh/config` foi modificado.
9. `rice restore 20261220-163854-448320-isolated-dc6143 --yes` terminou com código 0.
10. O estado de `~/.config`, `~/.ssh` e `~/.local/bin` foi comparado antes e depois, incluindo tipo, hash, modo, UID, GID e destino dos links.

Resultado: o estado restaurado ficou igual ao estado original.

| Verificação | Resultado |
|---|---|
| Hashes dos arquivos | Iguais aos originais |
| Permissões | `hyprland.lua` voltou ao modo `0640` |
| Propriedade | UID e GID iguais |
| Link válido | Destino original recuperado |
| Link quebrado | Recuperado como link para `/nao/existe` |
| Arquivo criado depois do backup | Movido para `displaced/` dentro do backup de segurança, com o conteúdo preservado |
| Cookie do PulseAudio | Permaneceu no destino e não foi copiado para o backup |
| Chave privada de teste | Permaneceu no destino e não foi copiada para o backup |
| Backup de segurança | `20261220-163902-575897-before-manual-restore-75e909`, integridade verificada |

O teste automatizado `tests/unit/test_backup_recovery.py` repete essa restauração.

## Backups corrompidos e incompletos

| Caso | Resultado |
|---|---|
| Conteúdo armazenado de `hyprland.lua` alterado dentro de uma cópia do backup | Restauração recusada com código 1. Problemas: `integridade divergente` e `conteúdo armazenado divergente`. O hash do destino permaneceu igual. |
| Manifesto alterado para `status: in_progress` | Restauração recusada com código 1. Problemas: `backup incompleto: estado in_progress` e divergência de integridade do manifesto. O destino permaneceu igual. |

## Histórico do zsh nos snapshots iniciais

Os snapshots `20261220-164432-178350-pre-visual-baseline-27c9ba`, `20261220-165301-905238-before-notification-fix-1fd23d` e `20261220-165351-401070-before-install-446c5c` incluem `~/.config/zsh/zhistory`. Esse arquivo é o `HISTFILE` definido em `~/.zshrc` e tinha 0 bytes no momento da cópia. Os backups foram preservados sem alteração.

A exclusão passou a reconhecer `zhistory`. A restauração de um backup anterior que contenha esse arquivo deixa o histórico atual sem alteração e restaura os demais itens. O teste `test_restore_of_older_backup_preserves_history_and_restores_other_files` verifica esse comportamento em ambiente isolado.

## Snapshot final

| Verificação | Resultado |
|---|---|
| Identificador | `20261220-165424-554589-pre-visual-final-3cc0a4` |
| Estado | `complete` |
| Itens | 191 |
| Ignorados | 10, incluindo `~/.config/zsh/zhistory` e `~/.config/pulse/cookie` |
| Erros | 0 |
| Integridade | `Backup íntegro` |
| Modo do diretório | 0700 |
| Tamanho | 932K |
| Configuração do mako | `~/.config/mako/config` incluída |
| Ativação D-Bus do mako | `~/.local/share/dbus-1/services/fr.emersion.mako.service` incluída |

Os quatro snapshots do ambiente ativo passaram na verificação de integridade ao final da auditoria.

## Critério de aprovação

A restauração isolada recuperou conteúdo, permissões, propriedade e links simbólicos. O backup é aprovado com essa evidência.

Pendência de baixa severidade: os diretórios de backups antigos listados acima mantêm modo `0775`. Eles não foram alterados para preservar os backups existentes.
