# Persistência SQLite

A persistência usa `sqlite3` da biblioteca padrão. O código fica em `core/rice_core/persistence/database.py`.

## Arquivos

| Modo | Banco |
|---|---|
| Sistema | `$XDG_STATE_HOME/rice/platform/rice.db` |
| Simulado | `$XDG_STATE_HOME/rice/mock/rice-mock.db` |

`RICE_DATABASE` altera o caminho.

O banco, `rice.db-wal` e `rice.db-shm` recebem permissão 0600. O diretório é privado. Um caminho de banco que seja link simbólico é recusado.

## Conteúdo

| Tabela | Conteúdo |
|---|---|
| `schema_migrations` | Versões aplicadas |
| `jobs` | Jobs |
| `job_logs` | Logs dos jobs |
| `audit` | Auditoria de operações |
| `events` | Eventos selecionados |
| `workflow_runs` | Execuções de workflows |
| `preferences` | Preferências internas, incluindo a sequência de eventos |
| `traces` | Spans |
| `operations_history` | Histórico de operações executadas |

NetworkManager, MPRIS, systemd e Hyprland continuam sendo as fontes de verdade dos seus domínios. O estado transitório dos snapshots permanece em memória. Tokens e credenciais não são armazenados neste banco.

## Schema e integridade

A versão atual do schema é 2. A migração 1 cria jobs, logs, auditoria, eventos, workflows e preferências. A migração 2 cria traces e histórico de operações. Cada migração ocorre em uma transação.

Um banco com versão maior que a suportada é recusado.

A conexão usa WAL, `synchronous=NORMAL`, chaves estrangeiras e `busy_timeout` de 10 segundos. Na abertura, `PRAGMA quick_check` verifica a integridade.

Se o banco estiver corrompido, o arquivo e seus arquivos WAL e SHM são movidos para nomes com sufixo `.corrupt-<data>`, e um banco novo é criado. `persistence.status` informa essa recuperação em `recovery`.

As consultas usam parâmetros SQL.

## Backup

`persistence.backup` usa a API de backup do SQLite para criar uma cópia consistente em `$XDG_STATE_HOME/rice/platform/backups/`, ou no diretório `mock/backups` no modo simulado. A cópia recebe permissão 0600 e passa por `PRAGMA integrity_check`.

Esse backup contém o banco da plataforma. O backup das configurações do ambiente continua sendo `rice backup`.

## Retenção

| Dado | Limite |
|---|---|
| Jobs concluídos | 30 dias e 1000 registros |
| Logs de job | 2000 linhas por job |
| Auditoria | 90 dias e 20000 registros |
| Eventos persistidos | 30 dias e 5000 registros |
| Traces | 2000 |
| Execuções de workflow | 500 |
| Histórico de operações | 10000 |
| Tamanho do banco | 64 MiB |

A retenção é aplicada no encerramento do daemon e por `persistence.retention`. Acima de 64 MiB, os traces são removidos, metade do histórico de operações mais antigo é removida e o banco passa por `VACUUM`.

## Consulta

```text
persistence.status
persistence.backup
persistence.retention
```
