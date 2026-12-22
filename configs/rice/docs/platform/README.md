# Plataforma RICE v0.2.0

A plataforma v0.2.0 adiciona um backend local ao RICE. O CLI, os SDKs e as futuras interfaces usam a mesma camada de aplicação. Os handlers dos 14 módulos da v0.1 continuam responsáveis pelas regras de cada domínio.

O backend é um monolito modular em Python. Ele usa a biblioteca padrão, PyYAML e SQLite. Não há serviço externo nem porta TCP.

## Componentes

| Componente | Local | Documento |
|---|---|---|
| Application Backend | `core/rice_core/application/` | [BACKEND.md](BACKEND.md) |
| Daemon | `rice-daemon`, `core/rice_core/daemon/` | [DAEMON.md](DAEMON.md) |
| API local e JSON-RPC | `core/rice_core/rpc/`, `core/rice_core/platform.py` | [API.md](API.md), [RPC-PROTOCOL.md](RPC-PROTOCOL.md) |
| State Engine | `core/rice_core/state/engine.py` | [STATE-ENGINE.md](STATE-ENGINE.md) |
| Event Engine | `core/rice_core/events/engine.py` | [EVENT-ENGINE.md](EVENT-ENGINE.md) |
| Job Engine | `core/rice_core/jobs/engine.py` | [JOB-ENGINE.md](JOB-ENGINE.md) |
| Capacidades e permissões | `core/rice_core/capabilities/engine.py` | [CAPABILITIES.md](CAPABILITIES.md), [SECURITY.md](SECURITY.md) |
| Providers | `core/rice_core/providers/registry.py` | [PROVIDERS.md](PROVIDERS.md) |
| Observabilidade | `core/rice_core/observability/engine.py` | [OBSERVABILITY.md](OBSERVABILITY.md) |
| Persistência SQLite | `core/rice_core/persistence/database.py` | [PERSISTENCE.md](PERSISTENCE.md) |
| Workflows | `core/rice_core/workflows/engine.py`, `modules/context-manager/workflows/` | [WORKFLOWS.md](WORKFLOWS.md) |
| Modo simulado | `core/rice_core/sandbox/mock.py`, `shared/fixtures/mock/` | [UI-SANDBOX.md](UI-SANDBOX.md) |
| SDKs | `shared/sdk/python/`, `shared/sdk/typescript/` | [SDK.md](SDK.md) |
| CLI | `core/rice_core/cli/` | [CLI-INTEGRATION.md](CLI-INTEGRATION.md) |
| Contratos | `shared/contracts/`, `shared/schemas/` | [API.md](API.md) |
| Unidades systemd de usuário | `systemd/user/rice-daemon*.service`, `systemd/user/rice-daemon*.socket` | [DAEMON.md](DAEMON.md) |

## Documentos de resultado

- [ARCHITECTURE-AUDIT.md](ARCHITECTURE-AUDIT.md): estado da v0.1 antes da implementação.
- [ARCHITECTURE.md](ARCHITECTURE.md): arquitetura da v0.2.
- [IMPLEMENTATION-REPORT.md](IMPLEMENTATION-REPORT.md): relatório da implementação e arquivos alterados.
- [TEST-RESULTS.md](TEST-RESULTS.md): resultados dos testes.
- [INTEGRATION-MATRIX.md](INTEGRATION-MATRIX.md): fluxos integrados.
- [PERFORMANCE.md](PERFORMANCE.md) e [PERFORMANCE-REPORT.md](PERFORMANCE-REPORT.md): medições.
- [SECURITY-REPORT.md](SECURITY-REPORT.md): verificações de segurança.
- [RELEASE-READINESS.md](RELEASE-READINESS.md): avaliação para release.
- [TESTING.md](TESTING.md): como executar os testes.
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md): problemas conhecidos.

## Uso rápido

```bash
./rice --version
./rice network status --json
./rice daemon status
./rice api status
./rice state network --json
./rice events list
./rice jobs list
./rice workflow list
./rice observability status
./rice dev mock start
./rice completion bash
```

O CLI inicia o daemon sob demanda. `RICE_BACKEND=local` ou a opção `--local` executam a camada de aplicação no processo do CLI, sem o socket.

O modo simulado usa `RICE_MOCK=1` ou os comandos `rice dev mock`. Ele possui socket, banco e estado próprios.
