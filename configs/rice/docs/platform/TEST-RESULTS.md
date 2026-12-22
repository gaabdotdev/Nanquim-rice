# Resultados dos testes — RICE Platform v0.2.0

Data: 20 de dezembro de 2026.

## Execuções da suíte completa

Comando:

```bash
python3 -m unittest discover -s tests -t .
```

| Execução | Duração | Resultado | Instrumentação |
|---|---:|---|---|
| Execução sem cobertura, registrada em `/tmp/rice-v02-results/suite2.txt` | 174,200 s | `Ran 267 tests`, `OK (skipped=1)` | Sem `trace` |
| Execução final, registrada em `/tmp/rice-v02-results/suite-final.txt` | 488,540 s | `Ran 267 tests`, `OK (skipped=1)` | `trace` da biblioteca padrão, incluindo subprocessos |

Nas duas execuções, 266 testes passaram e 1 foi ignorado. Não houve falha nem erro.

Teste ignorado:

| Teste | Classificação | Motivo registrado |
|---|---|---|
| `tests.integration.test_live_readonly.LiveReadOnlyTests.test_hyprland_ipc` | NOT_AVAILABLE | `IPC do Hyprland indisponível` |

O teste ignora a verificação quando `rice workspace list` retorna código 3. O ambiente de execução usava diretórios XDG isolados. Uma consulta posterior, `rice workspace list --json --local`, com `XDG_RUNTIME_DIR=/tmp/rice-v02-report-zFyq/run`, retornou código 3 e `O IPC do Hyprland não está disponível nesta sessão.` O socket do Hyprland da sessão existe em `/run/user/1000/hypr/39d7e209c79d451efab1b21151d5938289da838d_1797767454_1228065766/.socket.sock`. `hyprctl -j workspaces`, executado com `XDG_RUNTIME_DIR=/tmp/rice-v02-8SN8/run`, tentou acessar `/tmp/rice-v02-8SN8/run/hypr/.../.socket.sock` e terminou com código 4.

A baseline da v0.1 registrada na auditoria tinha 128 testes aprovados.

## Testes por arquivo

| Arquivo | Testes | Resultado |
|---|---:|---|
| `tests/contract/test_contracts.py` | 14 | PASS |
| `tests/integration/test_live_readonly.py` | 12 | 11 PASS, 1 NOT_AVAILABLE |
| `tests/integration/test_platform_flows.py` | 17 | PASS |
| `tests/integration/test_visual_clients.py` | 5 | PASS |
| `tests/performance/test_platform_performance.py` | 9 | PASS |
| `tests/reliability/test_platform_reliability.py` | 9 | PASS |
| `tests/security/test_platform_security.py` | 19 | PASS |
| `tests/security/test_security.py` | 12 | PASS |
| `tests/unit/test_application_defaults.py` | 5 | PASS |
| `tests/unit/test_backup_recovery.py` | 7 | PASS |
| `tests/unit/test_cli.py` | 9 | PASS |
| `tests/unit/test_clipboard.py` | 5 | PASS |
| `tests/unit/test_context.py` | 5 | PASS |
| `tests/unit/test_deployment.py` | 9 | PASS |
| `tests/unit/test_events.py` | 5 | PASS |
| `tests/unit/test_hyprland_config.py` | 6 | PASS |
| `tests/unit/test_media.py` | 13 | PASS |
| `tests/unit/test_module_commands.py` | 11 | PASS |
| `tests/unit/test_modules.py` | 10 | PASS |
| `tests/unit/test_network_parsers.py` | 8 | PASS |
| `tests/unit/test_platform_application.py` | 25 | PASS |
| `tests/unit/test_platform_engines.py` | 46 | PASS |
| `tests/unit/test_screenshots.py` | 6 | PASS |
| **Total** | **267** | **266 PASS, 1 NOT_AVAILABLE** |

## Cobertura por componente solicitado

| Componente | Testes executados | Classificação |
|---|---|---|
| Application Backend | Registro de todas as folhas do analisador, campos do contrato, consultas e comandos, aliases, validação, confirmação, erros e comparação entre execução local e daemon | PASS |
| Daemon | Inicialização sob demanda, encerramento, remoção do socket, reinício após SIGKILL, daemon duplicado, inatividade e desconexão de cliente | PASS |
| API | Requisições, respostas, notificações de eventos, erros, versão incompatível, payloads inválidos e limites | PASS |
| State Engine | Campos do snapshot, cache, categorias, expiração, dados desatualizados, invalidação por evento e indisponibilidade | PASS |
| Event Engine | Contrato, sequência, duplicatas, evento malformado, filtro, ordem, replay, lacuna, backpressure e persistência seletiva | PASS |
| Job Engine | Sucesso, progresso, logs, falha, cancelamento, timeout, idempotência, tipos e recuperação de jobs interrompidos | PASS |
| Permission Engine | Capacidade negada, restrição pelo cliente, lista permitida, operação privilegiada, confirmação e auditoria | PASS |
| Providers | Seleção, isolamento de domínio indisponível, registro duplicado e cobertura dos domínios | PASS |
| SQLite | Migrações, WAL, transação, concorrência, corrupção, link simbólico, backup, retenção, schema mais novo e parâmetros SQL | PASS |
| Workflows | Definições, execução, histórico, falha, compensação, cancelamento, código arbitrário, caminho inválido e idempotência | PASS |
| SDK Python | Exemplos de status, eventos e jobs; desconexão e erros | PASS |
| SDK TypeScript | Exemplo de eventos simulados e exemplo de status no fluxo D; verificação de tipos | PASS |
| Contratos | Arquivos gerados, schemas, versões, erros, métodos, operações, estados de jobs, eventos e workflows | PASS |

## Outras verificações

| Verificação | Resultado | Classificação |
|---|---|---|
| `python3 shared/contracts/generate.py --check` | Código 0, `Contratos verificados.` | PASS |
| Verificação de tipos do SDK TypeScript e dos exemplos com TypeScript 6.0.3 | Código 0 | PASS |
| `systemd-analyze verify` nas quatro unidades do daemon, com `HOME=/home/gaab` | Código 0 | PASS |
| `bash -n`, `zsh -n` e `fish -n` nos scripts gerados por `rice completion` | Código 0 nos três | PASS |
| `rice completion --help` | Código 0 | PASS |
| `./rice --version` | `rice 0.2.0` | PASS |
| Ativação por socket pelo systemd de usuário | Não executada; as unidades não foram instaladas | NOT_TESTED |
| Consulta ao systemd de usuário no ambiente isolado | `Failed to connect to user scope bus via local transport` | NOT_AVAILABLE |
| Conexão ao socket por processo de outro UID | Implementação presente; nenhum teste com segundo UID | NOT_TESTED |
| Execução do daemon como root | O código recusa UID 0; a suíte verificou que o daemon executa com o UID atual, diferente de 0. A inicialização como root não foi executada | NOT_TESTED |

Os testes de desempenho registram medições. Eles não aplicam limites de tempo. A única verificação de quantidade nesse grupo exige que 500 eventos sejam entregues.

## Cobertura de instruções

O pacote `coverage` não está instalado. A medição usou `trace` da biblioteca padrão. Um `sitecustomize.py` temporário, fora do repositório, gravou a cobertura de cada processo em `/tmp/rice-v02-results/coverage-all/`. Foram encontrados 405 diretórios de processos. Uma linha foi considerada executada quando foi executada em pelo menos um processo.

Referência adotada neste relatório para os arquivos críticos da plataforma: 80% das linhas executáveis. Essa referência não é verificada automaticamente pelos testes.

| Arquivo | Cobertura | Executadas | Não executadas | Referência de 80% |
|---|---:|---:|---:|---|
| `rice_core.application.errors` | 97,6% | 40 | 1 | Atendida |
| `rice_core.application.legacy` | 81,7% | 76 | 17 | Atendida |
| `rice_core.application.operations` | 95,2% | 378 | 19 | Atendida |
| `rice_core.application.service` | 85,8% | 151 | 25 | Atendida |
| `rice_core.capabilities.engine` | 94,6% | 105 | 6 | Atendida |
| `rice_core.cli.main` | 75,7% | 84 | 27 | Abaixo |
| `rice_core.cli.parser` | 91,3% | 115 | 11 | Atendida |
| `rice_core.cli.platform_commands` | 75,8% | 335 | 107 | Abaixo |
| `rice_core.daemon.lifecycle` | 86,5% | 147 | 23 | Atendida |
| `rice_core.daemon.server` | 81,6% | 381 | 86 | Atendida |
| `rice_core.events.engine` | 82,3% | 330 | 71 | Atendida |
| `rice_core.jobs.engine` | 83,5% | 303 | 60 | Atendida |
| `rice_core.observability.engine` | 93,9% | 169 | 11 | Atendida |
| `rice_core.persistence.database` | 92,8% | 231 | 18 | Atendida |
| `rice_core.platform` | 87,4% | 423 | 61 | Atendida |
| `rice_core.providers.registry` | 90,5% | 209 | 22 | Atendida |
| `rice_core.rpc.client` | 63,2% | 108 | 63 | Abaixo |
| `rice_core.rpc.framing` | 36,6% | 15 | 26 | Abaixo |
| `rice_core.sandbox.mock` | 68,7% | 167 | 76 | Abaixo |
| `rice_core.state.engine` | 84,8% | 128 | 23 | Atendida |
| `rice_core.workflows.engine` | 83,2% | 188 | 38 | Atendida |
| `rice_sdk.client` | 83,3% | 219 | 44 | Atendida |
| **Conjunto da tabela** | **83,7%** | **4302** | **835** | |

Em `rice_core.rpc.framing`, as linhas não executadas incluem o corpo de `FrameReader`, que não é chamado pelo servidor nem pelos clientes, e o trecho que substitui uma resposta maior que o limite.

Cobertura dos comandos dos módulos, no mesmo conjunto de processos:

| Arquivo | Cobertura |
|---|---:|
| `modules.application-defaults.python.commands` | 57,3% |
| `modules.clipboard.python.commands` | 56,9% |
| `modules.context-manager.python.commands` | 65,8% |
| `modules.devices.python.commands` | 21,1% |
| `modules.hyprland.python.commands` | 28,9% |
| `modules.media.python.commands` | 50,7% |
| `modules.network.python.commands` | 47,6% |
| `modules.notifications.python.commands` | 52,7% |
| `modules.power.python.commands` | 75,0% |
| `modules.screenshots.python.commands` | 53,1% |
| `modules.security.python.commands` | 76,9% |
| `modules.system-health.python.commands` | 81,0% |
| `modules.system-services.python.commands` | 42,0% |
| `modules.terminal.python.commands` | 86,3% |

A união de todos os 126 arquivos de cobertura registrados pelos processos foi 14122 de 24924 linhas executáveis, 56,7%. Esse conjunto inclui arquivos fora dos módulos listados acima e cópias de cobertura identificadas apenas pelo nome do arquivo.

## Avisos durante a suíte

A execução final emitiu `ResourceWarning`:

- `subprocess ... is still running`, em testes que iniciam o daemon por `tests/platform_support.py`;
- arquivos `BufferedReader` de pipes de subprocessos não fechados;
- `/proc/net/tcp` e `/proc/net/tcp6` não fechados em `tests/security/test_platform_security.py:64`;
- `unclosed database in <sqlite3.Connection object ...>` durante `test_stop_without_recording_is_unavailable`;
- arquivos não fechados por `trace.py`, associados à instrumentação de cobertura.

Os avisos não alteraram o resultado `OK`. Depois da suíte, a lista de processos continha um `rice-daemon`, PID 1660780, associado ao ambiente isolado `/tmp/rice-v02-8SN8/run`. Esse processo e o daemon iniciado pela verificação dos workflows, PID 1718183, foram encerrados depois com `rice daemon stop`.

## Alteração em teste da v0.1

`tests/unit/test_backup_recovery.py` exclui `.local/state/rice/platform` e `.local/state/rice/mock` da comparação feita após a restauração. A alteração evita comparar o banco SQLite da plataforma e seus arquivos WAL e SHM. Os 7 testes desse arquivo passaram.
