# SDKs

Os SDKs conectam ao socket Unix da API local e usam o protocolo descrito em [RPC-PROTOCOL.md](RPC-PROTOCOL.md).

## Python

Pacote: `shared/sdk/python/rice_sdk/`. Requer Python 3.11 ou superior e não possui dependências externas.

```python
import sys
sys.path.insert(0, "shared/sdk/python")

from rice_sdk import RiceClient, RiceError

with RiceClient() as client:
    print(client.hello())
    print(client.network_status())
    print(client.state("network"))
```

`RiceClient(mock=True)` conecta ao socket simulado.

Métodos: `connect`, `disconnect`, `reconnect`, `hello`, `call`, `execute`, `query`, `invoke`, `state`, `network_status`, `media_status`, `system_status`, `jobs`, `job`, `job_logs`, `submit_job`, `cancel_job`, `wait_job`, `workflows`, `execute_workflow`, `events`, `subscribe`, `unsubscribe`, `notifications`, `stream_events`, `mock_emit` e `mock_scenario`.

Erros da API geram `RiceError`, com `code`, `message`, `context` e `recoverable`. Socket ausente ou conexão encerrada geram `NOT_AVAILABLE`.

## TypeScript

Cliente: `shared/sdk/typescript/src/client.ts`. Tipos gerados: `shared/sdk/typescript/src/contract.ts`. O cliente usa somente o módulo `node:net`. O pacote declara Node.js 22.6 ou superior.

Execução direta:

```bash
node --experimental-strip-types shared/sdk/examples/typescript/status.ts
```

Métodos: `connect`, `reconnect`, `disconnect`, `hello`, `call`, `execute`, `invoke`, `state`, `stateAll`, `networkStatus`, `mediaStatus`, `systemStatus`, `jobs`, `job`, `jobLogs`, `submitJob`, `cancelJob`, `waitJob`, `workflows`, `executeWorkflow`, `events`, `subscribe`, `unsubscribe`, `onNotification`, `onEvent`, `mockEmit` e `mockScenario`.

`shared/sdk/examples/typescript/package.json` declara `"type": "module"`, para que os exemplos com `await` no nível superior sejam tratados como módulos ES.

Verificação de tipos executada com TypeScript 6.0.3 e as definições `@types/node` 22.20.0 instaladas em outro projeto local:

```bash
node /home/gaab/.local/share/nvim/mason/packages/typescript-language-server/node_modules/typescript/lib/tsc.js \
  --noEmit --strict --target es2022 --module nodenext --moduleResolution nodenext \
  --allowImportingTsExtensions --typeRoots /home/gaab/Documentos/gitHub/Portifolio/node_modules/@types \
  --types node --skipLibCheck \
  shared/sdk/typescript/src/client.ts \
  shared/sdk/examples/typescript/status.ts \
  shared/sdk/examples/typescript/mock-events.ts
```

O comando terminou com código 0. O repositório não inclui `@types/node` nem o compilador TypeScript como dependência.

## Contratos compartilhados

`shared/contracts/generate.py` gera os contratos JSON, os schemas e `shared/sdk/typescript/src/contract.ts` a partir do registro de operações e dos engines. O teste de contratos verifica se os arquivos gerados estão atualizados e se o contrato TypeScript corresponde às operações.

O cliente Python usa os nomes dos métodos definidos no mesmo contrato.

## Exemplos

| Exemplo | Função |
|---|---|
| `shared/sdk/examples/python/status.py` | Status do sistema, rede, mídia, estado e jobs |
| `shared/sdk/examples/python/events.py` | Assinatura de eventos; `--emit` emite evento simulado |
| `shared/sdk/examples/python/jobs.py` | Lista jobs; `--submit` inicia e aguarda um job |
| `shared/sdk/examples/typescript/status.ts` | Status, rede, música, estado e jobs |
| `shared/sdk/examples/typescript/mock-events.ts` | Assina eventos simulados, emite `media.track.changed` e lê o estado de mídia |

```bash
PYTHONPATH=shared/sdk/python python3 shared/sdk/examples/python/status.py
RICE_MOCK=1 node --experimental-strip-types shared/sdk/examples/typescript/status.ts
```
