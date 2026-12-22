# API local

A API usa JSON-RPC 2.0 sobre socket Unix. O protocolo de transporte está descrito em [RPC-PROTOCOL.md](RPC-PROTOCOL.md).

## Versões

| Item | Versão |
|---|---|
| Protocolo | JSON-RPC 2.0 |
| API | 1 |
| Schema | 1 |
| Backend | 0.2.0 |

`rpc.hello` devolve essas versões, o modo `system` ou `mock`, o framing, o limite de mensagem e `deprecated_methods`. Uma versão de API ou de protocolo diferente da suportada retorna `INCOMPATIBLE_VERSION`.

A lista `deprecated_methods` está vazia nesta versão. A estratégia declarada no contrato é anunciar métodos removidos nessa lista antes que deixem de responder.

## Métodos da plataforma

```text
rpc.hello             rpc.methods          rpc.ping              rpc.cancel
system.version        system.capabilities  system.status         system.health
operation.list        operation.execute    cli.invoke
daemon.status         daemon.shutdown
state.get             state.get_system     state.get_network     state.get_media
state.get_desktop     state.get_hardware   state.get_terminal    state.get_power
state.get_services    state.get_security   state.get_context
events.list           events.persisted     events.status
events.subscribe      events.unsubscribe
jobs.list             jobs.get             jobs.status           jobs.logs
jobs.cancel           jobs.submit          jobs.types
workflows.list        workflows.get        workflows.execute     workflows.history
providers.list        providers.health
capabilities.list     audit.list
observability.status  observability.logs   observability.metrics
observability.trace   observability.health
persistence.status    persistence.backup   persistence.retention
```

No modo simulado também existem `mock.scenarios`, `mock.scenario`, `mock.emit` e `mock.reset`. No daemon do sistema, esses métodos retornam `NOT_FOUND`.

Cada uma das 187 operações registradas também pode ser chamada pelo identificador, por exemplo `network.status` e `media.status`. Os aliases estão em [BACKEND.md](BACKEND.md).

`rpc.cancel` responde `cancelled: false` e indica `jobs.cancel`. Requisições síncronas são processadas em sequência em cada conexão. O cancelamento de operações longas usa jobs.

## Chamada de operação

```json
{"jsonrpc": "2.0", "id": 1, "method": "operation.execute",
 "params": {"operation": "network.status", "arguments": {}}}
```

Operações que exigem confirmação precisam de `"confirmed": true`.

`cli.invoke` recebe `argv` e, opcionalmente, `cwd`:

```json
{"jsonrpc": "2.0", "id": 2, "method": "cli.invoke",
 "params": {"argv": ["network", "status", "--json"]}}
```

## Metadados

`params._meta` aceita:

- `correlation_id`: texto usado como identificador de correlação;
- `capabilities`: lista que restringe as capacidades concedidas pela política.

Os resultados que são objetos recebem `correlation_id` quando ainda não possuem esse campo.

## Erros

O objeto `error.data` contém:

```json
{
  "code": "NOT_FOUND",
  "message": "Operação desconhecida: exemplo.",
  "context": {"operation": "exemplo"},
  "recoverable": false
}
```

| Código | Código JSON-RPC |
|---|---|
| `INVALID_REQUEST` | -32600 |
| `INVALID_ARGUMENT` | -32602 |
| `NOT_FOUND` | -32601 |
| `INTERNAL_ERROR` | -32603 |
| JSON inválido | -32700 |
| Demais códigos | -32000 |

Códigos disponíveis: `INVALID_REQUEST`, `INVALID_ARGUMENT`, `UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `NOT_AVAILABLE`, `NOT_CONFIGURED`, `CONFLICT`, `TIMEOUT`, `CANCELLED`, `RATE_LIMITED`, `PROVIDER_ERROR`, `INTERNAL_ERROR`, `CONFIRMATION_REQUIRED` e `INCOMPATIBLE_VERSION`.

`UNAUTHORIZED` está definido no contrato. A recusa de conexão de outro UID fecha a conexão sem resposta JSON-RPC.

Erros internos enviam ao cliente a mensagem `Erro interno ao processar a requisição.` O detalhe técnico é gravado no log. As respostas não incluem stack traces.

Os códigos de saída dos handlers são convertidos assim: 1 para `PROVIDER_ERROR`, 2 para `INVALID_ARGUMENT`, 3 para `NOT_AVAILABLE`, 4 para `CONFIRMATION_REQUIRED` e 5 para `CONFLICT`.

## Contratos

| Arquivo | Conteúdo |
|---|---|
| `shared/contracts/api/api-v1.json` | Métodos, aliases, operações, erros, capacidades, estados e categorias |
| `shared/contracts/events/events-v1.json` | Eventos conhecidos e compatibilidade com a v0.1 |
| `shared/contracts/errors/errors-v1.json` | Códigos de erro |
| `shared/schemas/api/` | Requisição, resposta, notificação, resultado de operação e envelope do CLI |
| `shared/schemas/events/event.json` | Evento |
| `shared/schemas/errors/error.json` | Erro |
| `shared/schemas/jobs/job.json` | Job |
| `shared/schemas/state/state-snapshot.json` | Snapshot |
| `shared/schemas/workflows/workflow.json` | Workflow |
| `shared/schemas/providers/provider.json` | Provider |
| `shared/sdk/typescript/src/contract.ts` | Tipos TypeScript gerados |

Geração e verificação:

```bash
python3 shared/contracts/generate.py
python3 shared/contracts/generate.py --check
```

## Comandos

```bash
rice api status
rice api capabilities
rice api methods
rice api operations
rice api call rpc.ping
rice api call network.status --params '{}'
```
