# Relatório de implementação — RICE Platform v0.2.0

Data: 20 de dezembro de 2026.

Repositório: `~/Documentos/gitHub/RICE`.

Branch: `main`. HEAD: `4dfdba7`. Nenhum commit foi criado para a plataforma v0.2.0.

## 1. Resumo executivo

A v0.2.0 adiciona um backend local ao RICE, executado pelo `rice-daemon` e acessado por JSON-RPC 2.0 em socket Unix. O backend reutiliza os handlers dos 14 módulos e dos comandos da v0.1. O registro contém 187 operações: 109 consultas e 78 comandos.

Foram implementados a camada de aplicação, o daemon, a API local, o roteamento de operações, o State Engine, o Event Engine, o Job Engine, o controle de capacidades, o registro de providers, a observabilidade, a persistência SQLite, o Workflow Engine, o modo simulado, os SDKs Python e TypeScript e a integração do CLI.

A suíte completa executou 267 testes em 488,540 s, com instrumentação de cobertura: 266 aprovados e 1 ignorado. Uma execução anterior sem instrumentação executou os mesmos 267 testes em 174,200 s, com o mesmo resultado. O teste ignorado foi `test_hyprland_ipc`, com a mensagem `IPC do Hyprland indisponível`.

A decisão de release está em [RELEASE-READINESS.md](RELEASE-READINESS.md): pronta com limitações documentadas.

## 2. Arquitetura final

A plataforma é um monolito modular em Python 3.13.5. O daemon reúne a API, a camada de aplicação e os engines no mesmo processo. O modo simulado usa outro processo do mesmo executável, iniciado com `--mock`.

```text
CLI · SDK Python · SDK TypeScript
              │
   JSON-RPC 2.0 em socket Unix
              │
         rice-daemon
              │
    core/rice_core/platform.py
              │
 Application Service e registro de operações
              │
 State · Events · Jobs · Capabilities · Workflows
 Providers · Observability · Persistence
              │
 handlers da v0.1 e dos 14 módulos
```

Detalhes em [ARCHITECTURE.md](ARCHITECTURE.md). A auditoria anterior à implementação está em [ARCHITECTURE-AUDIT.md](ARCHITECTURE-AUDIT.md).

## 3. Application Backend

`core/rice_core/application/` contém o registro de operações, a execução, a chamada dos handlers existentes e os erros padronizados.

Cada operação declara identificador, tipo, classificação, capacidade, confirmação, timeout declarado, auditoria, parâmetros e schemas. O timeout declarado da operação é informação do contrato. A execução síncrona não aplica esse valor como limite próprio. A opção global `--timeout` continua sendo repassada ao handler.

`cli.invoke` devolve a saída produzida pelos handlers, preservando a apresentação da v0.1. As execuções dentro do processo são serializadas por um bloqueio, porque os handlers escrevem na saída padrão.

## 4. Daemon

O executável `rice-daemon` inicia o backend, atende o socket, recusa execução como root e recusa um segundo daemon no mesmo socket. O CLI inicia o daemon sob demanda. O processo iniciado pelo CLI recebe `--idle-timeout 900`.

As quatro unidades systemd de usuário estão no repositório. `systemd-analyze verify` aceitou as quatro unidades com código 0. Elas não foram instaladas nem habilitadas. A ativação por socket do systemd não foi executada por teste automatizado.

No ambiente isolado `/tmp/rice-v02-8SN8`, o processo `rice-daemon --idle-timeout 900.0`, PID 1660780, iniciado às 20:50:07, permaneceu em execução depois da suíte. Seu log registra requisições até 21:01:43. A verificação dos workflows iniciou outro daemon, PID 1718183, no ambiente temporário `/tmp/rice-v02-report-zFyq`. Os dois processos foram encerrados com `rice daemon stop` nos respectivos ambientes, ambos com código 0 e a mensagem `Daemon encerrado.` Depois disso, nenhum processo `rice-daemon` permaneceu em execução, e os sockets desses ambientes foram removidos. O diretório de runtime do usuário, `/run/user/1000/rice`, não continha socket do daemon.

## 5. API

A API usa JSON-RPC 2.0 com uma mensagem JSON por linha. O limite é 1 MiB. O socket do sistema é `$XDG_RUNTIME_DIR/rice/rice.sock`; o socket simulado é `$XDG_RUNTIME_DIR/rice/mock/rice.sock`.

O contrato `shared/contracts/api/api-v1.json` contém 54 métodos da plataforma, 18 aliases e 187 operações. Versões: protocolo JSON-RPC 2.0, API 1, schema 1, backend 0.2.0.

`rpc.cancel` responde que o cancelamento de operações assíncronas usa `jobs.cancel`. Requisições síncronas não são canceladas individualmente.

`core/rice_core/rpc/framing.py` define `FrameReader`. O servidor e os clientes não usam essa classe; eles leem as linhas diretamente. A cobertura desse arquivo foi 36,6%.

## 6. Contratos

`shared/contracts/generate.py` gera os contratos JSON, os schemas e os tipos TypeScript. `python3 shared/contracts/generate.py --check` terminou com código 0 e a mensagem `Contratos verificados.`

Os 14 testes de `tests/contract/test_contracts.py` passaram. A validação usa o verificador de subconjunto de JSON Schema em `tests/platform_support.py`, porque o pacote `jsonschema` não está instalado.

## 7. State Engine

O State Engine mantém snapshots em memória para system, hardware, network, media, desktop, terminal, power, services, security e context. Cada snapshot informa dados, fonte, timestamp, disponibilidade, idade, TTL, estado de atualização e indicador `stale`.

A atualização ocorre na consulta quando o cache expira ou quando um evento invalida a categoria. O State Engine não consulta CPU, temperatura ou bateria periodicamente em segundo plano.

## 8. Event Engine

Os eventos incluem `id`, `sequence`, `name`, `schema_version`, `occurred_at`, `timestamp`, `source`, `correlation_id` e `payload`. Os campos da v0.1 permanecem.

Há sequência, deduplicação, filtros, replay por cursor, indicação de lacuna, fila de 256 mensagens por assinatura e persistência seletiva. A ponte com a v0.1 lê `$XDG_STATE_HOME/rice/events/events.jsonl` a cada 0,5 segundo e conecta a `$XDG_RUNTIME_DIR/rice/events.sock` quando esse socket existe. Os adaptadores da v0.1 continuam responsáveis por Hyprland, D-Bus, MPRIS, NetworkManager, UPower, systemd, notificações, sessão e udev.

## 9. Job Engine

Os jobs possuem os estados `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCEL_REQUESTED`, `CANCELLED` e `TIMED_OUT`. Há nove tipos registrados. A concorrência máxima é de 2 jobs.

O cancelamento passa por `CANCEL_REQUESTED` e só registra `CANCELLED` depois que o processo termina. Após reinício, jobs interrompidos passam para `FAILED` com erro `INTERRUPTED`.

No modo simulado, os jobs usam um executor simulado.

## 10. Capability Engine

As 187 operações declaram capacidade. Classificação: 109 somente leitura, 57 alteração de estado, 11 reversíveis, 8 destrutivas e 2 privilegiadas (`install` e `update`).

A política opcional em `$XDG_CONFIG_HOME/rice/platform.yaml` pode negar capacidades. A lista enviada pelo cliente em `params._meta.capabilities` somente restringe as capacidades concedidas.

As capacidades restringem solicitações feitas pela API. Elas não isolam processos executados com o mesmo UID.

## 11. Providers

O registro descreve providers de network, media, desktop, system, power, services, terminal, audio, devices, notifications e clipboard. O provider Spotify Web API informa `NOT_CONFIGURED` quando a integração não está habilitada e configurada.

Os providers informam disponibilidade e seleção. As operações continuam sendo executadas pelos handlers dos módulos da v0.1.

O teste `test_provider_failure_does_not_stop_other_modules` iniciou o daemon com um `PATH` sem as ferramentas externas. O provider de rede ficou indisponível, o provider do sistema permaneceu disponível e `modules` respondeu com código 0.

## 12. Observability

Os logs JSONL incluem módulo, operação, identificadores de requisição e correlação, duração, status e código de erro quando disponíveis. As métricas ficam na memória do daemon. Os spans `api.gateway`, `application.use_case`, `domain.module` e `provider.adapter` são gravados em `traces`.

A instrumentação é local. Não há SDK nem coletor OpenTelemetry instalado.

## 13. Persistence

O SQLite usa schema versão 2, WAL, migrações em transação, verificação de integridade, quarentena de banco corrompido, backup consistente e retenção. O banco do sistema é `$XDG_STATE_HOME/rice/platform/rice.db`. O banco simulado é `$XDG_STATE_HOME/rice/mock/rice-mock.db`.

No ambiente isolado `/tmp/rice-v02-8SN8`, `rice.db` tinha 250 kB, `rice.db-wal` tinha 4,1 MB e `rice.db-shm` tinha 33 kB. Os três arquivos tinham permissão 0600. O fechamento do banco executa `PRAGMA wal_checkpoint(TRUNCATE)`.

Processos do CLI que abrem o banco local não chamam `close_all()` ao terminar. A suíte registrou `ResourceWarning: unclosed database` durante `test_stop_without_recording_is_unavailable`.

## 14. Workflow Engine

As definições ficam em `modules/context-manager/workflows/`: `development-start`, `homelab-check` e `system-audit`.

Execução em ambiente temporário isolado, em 20 de dezembro de 2026, por volta de 21:08:

| Workflow | Estado do job | Estado do resultado | Etapas |
|---|---|---|---|
| `system-audit` | `SUCCEEDED` | `COMPLETED_WITH_ERRORS` | `status`, `services.status`, `config.validate` e `security.audit` com código 0; `doctor` com código 1 e `on_failure: continue` |
| `development-start` | `SUCCEEDED` | `SUCCEEDED` | 5 etapas com código 0 |
| `homelab-check` | `SUCCEEDED` | `SUCCEEDED` | 5 etapas com código 0 |

O job de `system-audit` terminou como `SUCCEEDED`, e a mensagem do CLI foi `Workflow system-audit: SUCCEEDED.`, enquanto o resultado interno do workflow foi `COMPLETED_WITH_ERRORS`. O estado detalhado fica em `result.state`.

O diagnóstico executado nesse ambiente informou 58 OK, 14 WARNING, 3 ERROR, 16 NOT_AVAILABLE e 2 NOT_TESTED. O IPC do Hyprland apareceu como `NOT_AVAILABLE`, com `socket de comando não encontrado`, porque o diretório de runtime era isolado.

Limitações das definições:

- `development-start` consulta o perfil, as dependências e as sessões. Não prepara o Mise, não cria sessão do Kitty e não inicia aplicativos.
- `homelab-check` consulta rede, rotas, DNS, conectividade e relatório. Não possui etapa separada de descoberta de hosts.
- O campo `timeout` de uma etapa é aceito pela validação e não é aplicado individualmente.
- `rice workflow execute` envia `confirmed: true`.
- O teste `test_workflows_cli` aceita o estado `SUCCEEDED` ou `FAILED` para a execução de `system-audit`.

## 15. UI Sandbox

O modo simulado usa socket, banco, diretórios XDG, providers e eventos separados. As fixtures ficam em `shared/fixtures/mock/`.

Os testes `test_mock_mode_does_not_change_real_state` e `test_mock_unavailable_does_not_fall_back` passaram.

Durante o desenvolvimento, antes da inclusão do executor simulado de jobs, uma execução de `backup.create` no modo simulado criou backups dentro do estado isolado do mock, em `/tmp/rice-v02-8SN8/state/rice/mock/xdg/state/rice/backups`. Depois da correção, o job simulado informa que nenhuma alteração real foi feita.

## 16. SDKs

O SDK Python fica em `shared/sdk/python/rice_sdk/`. O SDK TypeScript fica em `shared/sdk/typescript/src/`. Os exemplos ficam em `shared/sdk/examples/`.

Os exemplos Python `status.py`, `events.py` e `jobs.py` foram executados por `test_python_sdk_examples`, aprovado.

A verificação TypeScript 6.0.3 foi repetida durante a elaboração deste relatório e terminou com código 0:

```bash
node /home/gaab/.local/share/nvim/mason/packages/typescript-language-server/node_modules/typescript/lib/tsc.js \
  --noEmit --strict --target es2022 --module nodenext --moduleResolution nodenext \
  --allowImportingTsExtensions --typeRoots /home/gaab/Documentos/gitHub/Portifolio/node_modules/@types \
  --types node --skipLibCheck \
  shared/sdk/typescript/src/client.ts \
  shared/sdk/examples/typescript/status.ts \
  shared/sdk/examples/typescript/mock-events.ts
```

As definições `@types/node` usadas têm versão 22.20.0 e estão em outro projeto local. O repositório não inclui essas definições nem o compilador como dependência.

## 17. CLI

`./rice --version` informa `rice 0.2.0`. O CLI envia comandos compatíveis ao daemon por `cli.invoke`. Se o daemon não estiver disponível, executa a camada de aplicação no próprio processo, exceto no modo simulado.

`RICE_BACKEND=local` e `--local` mantêm a execução local.

`rice --help` lista os comandos da plataforma. `rice completion --help` terminou com código 0. Os scripts gerados para Bash, Zsh e Fish passaram em `bash -n`, `zsh -n` e `fish -n`, com código 0.

`rice` sem argumentos mantém o menu do módulo de terminal em um terminal. `rice palette` lista as operações do registro, exceto as que começam por `install` e `restore`.

## 18. Segurança

Os controles e os resultados estão em [SECURITY.md](SECURITY.md) e [SECURITY-REPORT.md](SECURITY-REPORT.md).

A API recusa comandos do terminal fora da lista de consultas permitidas. Não há método genérico de execução de shell.

## 19. Performance

As medições estão em [PERFORMANCE-REPORT.md](PERFORMANCE-REPORT.md). Na medição sem instrumentação de cobertura, o daemon respondeu ao primeiro ping em 192,405 ms, a mediana de `rpc.ping` foi 0,131 ms, o RSS do daemon em repouso foi 45860 KiB e a CPU em repouso foi 0,0%.

## 20. Testes individuais

Os resultados estão em [TEST-RESULTS.md](TEST-RESULTS.md). Os testes unitários da plataforma incluem 25 testes de aplicação e 46 testes dos engines.

## 21. Testes integrados

Os fluxos estão em [INTEGRATION-MATRIX.md](INTEGRATION-MATRIX.md). Os fluxos A, B, C, D e E passaram. O fluxo B e o fluxo C usaram o modo simulado. O fluxo E executou instalação em modo de simulação, backup e restauração com `--local`.

## 22. Compatibilidade v0.1

A suíte inclui os testes anteriores da v0.1. `test_local_and_daemon_results_match` compara resultados locais e resultados obtidos pelo daemon. O envelope JSON e os códigos de saída permanecem.

`tests/unit/test_backup_recovery.py` passou a excluir da comparação de restauração os diretórios `.local/state/rice/platform` e `.local/state/rice/mock`. Esses diretórios contêm o banco da plataforma e seus arquivos WAL e SHM, que mudam durante os comandos. A comparação dos demais arquivos restaurados continua ativa.

As correções de letras do módulo de mídia estão no commit `4dfdba7`. `git diff --stat HEAD -- modules/media tests/unit/test_media.py` não mostrou alterações posteriores nesses arquivos.

## 23. Pendências

- A ativação por socket do systemd não foi executada. As unidades não foram instaladas.
- A recusa de conexão de outro UID está implementada com `SO_PEERCRED` e não foi testada com um segundo usuário.
- `test_hyprland_ipc` foi ignorado no ambiente de teste. A consulta `rice workspace list --json --local`, executada com o diretório de runtime isolado `/tmp/rice-v02-report-zFyq/run`, retornou código 3 e `O IPC do Hyprland não está disponível nesta sessão.`
- O timeout declarado das operações não é aplicado pela execução síncrona.
- O timeout individual das etapas de workflow não é aplicado.
- O cancelamento individual de requisições síncronas não está disponível.
- O job de workflow pode terminar como `SUCCEEDED` quando o resultado do workflow é `COMPLETED_WITH_ERRORS`.
- `FrameReader` não é usado pelo servidor nem pelos clientes.
- A suíte emitiu avisos `ResourceWarning` de subprocessos ainda em execução, arquivos de pipe não fechados, arquivos `/proc/net/tcp` e `/proc/net/tcp6` não fechados e conexões SQLite não fechadas. Esses avisos não fizeram os testes falhar.
- O fluxo de evento de mídia foi validado no modo simulado. A integração com eventos reais depende do observador de eventos da v0.1.
- Nenhuma interface gráfica foi desenvolvida.

## 24. Instruções de uso

```bash
./rice --version
./rice network status --json
./rice daemon status
./rice daemon start
./rice daemon stop
./rice api status
./rice api capabilities
./rice state --json
./rice events list
./rice events subscribe --duration 5
./rice jobs list
./rice jobs submit diagnostics.doctor --wait
./rice workflow list
./rice workflow execute system-audit --wait
./rice observability status
./rice observability metrics
./rice dev mock start
./rice dev mock emit media.track.changed
./rice dev mock stop
./rice completion bash
```

Execução sem daemon:

```bash
RICE_BACKEND=local rice network status
rice network status --local
```

Testes:

```bash
python3 -m unittest discover -s tests -t . -v
python3 shared/contracts/generate.py --check
```

## Arquivos modificados

| Arquivo | Alteração |
|---|---|
| `core/rice_core/__init__.py` | Versão alterada de `0.1.0` para `0.2.0` |
| `core/rice_core/cli/main.py` | CLI encaminha comandos compatíveis à API e usa a camada de aplicação |
| `core/rice_core/cli/parser.py` | Ajuda com os comandos da plataforma e com `events list` e `events subscribe` |
| `tests/unit/test_backup_recovery.py` | Comparação de restauração exclui os diretórios de estado da plataforma e do modo simulado |

## Arquivos criados

Código da plataforma:

- `rice-daemon`
- `core/rice_core/platform.py`
- `core/rice_core/application/__init__.py`
- `core/rice_core/application/errors.py`
- `core/rice_core/application/legacy.py`
- `core/rice_core/application/operations.py`
- `core/rice_core/application/service.py`
- `core/rice_core/capabilities/__init__.py`
- `core/rice_core/capabilities/engine.py`
- `core/rice_core/cli/platform_commands.py`
- `core/rice_core/daemon/__init__.py`
- `core/rice_core/daemon/lifecycle.py`
- `core/rice_core/daemon/server.py`
- `core/rice_core/events/engine.py`
- `core/rice_core/jobs/__init__.py`
- `core/rice_core/jobs/engine.py`
- `core/rice_core/observability/__init__.py`
- `core/rice_core/observability/engine.py`
- `core/rice_core/persistence/__init__.py`
- `core/rice_core/persistence/database.py`
- `core/rice_core/providers/__init__.py`
- `core/rice_core/providers/registry.py`
- `core/rice_core/rpc/__init__.py`
- `core/rice_core/rpc/client.py`
- `core/rice_core/rpc/framing.py`
- `core/rice_core/sandbox/__init__.py`
- `core/rice_core/sandbox/mock.py`
- `core/rice_core/state/engine.py`
- `core/rice_core/workflows/__init__.py`
- `core/rice_core/workflows/engine.py`

Workflows, contratos, fixtures e SDKs:

- `modules/context-manager/workflows/development-start.yaml`
- `modules/context-manager/workflows/homelab-check.yaml`
- `modules/context-manager/workflows/system-audit.yaml`
- `shared/contracts/api/api-v1.json`
- `shared/contracts/errors/errors-v1.json`
- `shared/contracts/events/events-v1.json`
- `shared/contracts/generate.py`
- `shared/fixtures/mock/artwork.svg`
- `shared/fixtures/mock/scenarios.json`
- `shared/schemas/api/cli-envelope.json`
- `shared/schemas/api/jsonrpc-notification.json`
- `shared/schemas/api/jsonrpc-request.json`
- `shared/schemas/api/jsonrpc-response.json`
- `shared/schemas/api/operation-result.json`
- `shared/schemas/errors/error.json`
- `shared/schemas/events/event.json`
- `shared/schemas/jobs/job.json`
- `shared/schemas/providers/provider.json`
- `shared/schemas/state/state-snapshot.json`
- `shared/schemas/workflows/workflow.json`
- `shared/sdk/python/pyproject.toml`
- `shared/sdk/python/rice_sdk/__init__.py`
- `shared/sdk/python/rice_sdk/client.py`
- `shared/sdk/typescript/package.json`
- `shared/sdk/typescript/src/client.ts`
- `shared/sdk/typescript/src/contract.ts`
- `shared/sdk/examples/python/status.py`
- `shared/sdk/examples/python/events.py`
- `shared/sdk/examples/python/jobs.py`
- `shared/sdk/examples/typescript/status.ts`
- `shared/sdk/examples/typescript/mock-events.ts`
- `shared/sdk/examples/typescript/package.json`

Unidades systemd:

- `systemd/user/rice-daemon.service`
- `systemd/user/rice-daemon.socket`
- `systemd/user/rice-daemon-mock.service`
- `systemd/user/rice-daemon-mock.socket`

Testes:

- `tests/platform_support.py`
- `tests/contract/__init__.py`
- `tests/contract/test_contracts.py`
- `tests/integration/test_platform_flows.py`
- `tests/performance/__init__.py`
- `tests/performance/test_platform_performance.py`
- `tests/reliability/__init__.py`
- `tests/reliability/test_platform_reliability.py`
- `tests/security/test_platform_security.py`
- `tests/unit/test_platform_application.py`
- `tests/unit/test_platform_engines.py`

Documentação:

- `docs/platform/README.md`
- `docs/platform/ARCHITECTURE-AUDIT.md`
- `docs/platform/ARCHITECTURE.md`
- `docs/platform/BACKEND.md`
- `docs/platform/DAEMON.md`
- `docs/platform/API.md`
- `docs/platform/RPC-PROTOCOL.md`
- `docs/platform/STATE-ENGINE.md`
- `docs/platform/EVENT-ENGINE.md`
- `docs/platform/JOB-ENGINE.md`
- `docs/platform/SECURITY.md`
- `docs/platform/CAPABILITIES.md`
- `docs/platform/PROVIDERS.md`
- `docs/platform/OBSERVABILITY.md`
- `docs/platform/PERSISTENCE.md`
- `docs/platform/WORKFLOWS.md`
- `docs/platform/UI-SANDBOX.md`
- `docs/platform/SDK.md`
- `docs/platform/CLI-INTEGRATION.md`
- `docs/platform/PERFORMANCE.md`
- `docs/platform/TESTING.md`
- `docs/platform/TROUBLESHOOTING.md`
- `docs/platform/IMPLEMENTATION-REPORT.md`
- `docs/platform/TEST-RESULTS.md`
- `docs/platform/INTEGRATION-MATRIX.md`
- `docs/platform/PERFORMANCE-REPORT.md`
- `docs/platform/SECURITY-REPORT.md`
- `docs/platform/RELEASE-READINESS.md`
