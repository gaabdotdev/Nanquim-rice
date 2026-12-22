# Job Engine

O Job Engine executa operações assíncronas de tipos registrados. O arquivo é `core/rice_core/jobs/engine.py`. O cliente não pode enviar scripts ou comandos arbitrários.

## Estados

```text
QUEUED
RUNNING
SUCCEEDED
FAILED
CANCEL_REQUESTED
CANCELLED
TIMED_OUT
```

O cancelamento primeiro registra `CANCEL_REQUESTED`. O estado `CANCELLED` é gravado depois que o processo do job e seu grupo de processos terminam.

## Tipos registrados

| Tipo | Módulo | Timeout padrão |
|---|---|---|
| `network.benchmark` | network | 600 s |
| `network.diagnose` | network | 120 s |
| `diagnostics.doctor` | core | 300 s |
| `backup.create` | core | 900 s |
| `backup.verify` | core | 300 s |
| `deployment.verify` | core | 300 s |
| `deployment.dry_run` | core | 300 s |
| `health.report` | system-health | 120 s |
| `workflow.execute` | workflows | 900 s |

Cada tipo aceita apenas os parâmetros declarados. Parâmetros desconhecidos retornam `INVALID_ARGUMENT`. O timeout solicitado deve estar entre 0 e 3600 segundos.

`rice jobs types` lista os tipos e os parâmetros aceitos.

## Modelo

Cada job possui `id` no formato `job_` seguido de 16 caracteres hexadecimais, `type`, `module`, `state`, `progress`, `created_at`, `started_at`, `finished_at`, `result`, `error`, `timeout`, `correlation_id`, `idempotency_key`, `cancel_requested`, `pid` e `params`. Os logs ficam na tabela `job_logs`.

Uma chave de idempotência repetida devolve o job existente com `idempotent_replay: true`.

## Execução

No modo do sistema, jobs baseados em operações iniciam o executável `rice` em um processo filho, com `RICE_APPLICATION_LOCAL=1`, em uma nova sessão de processos. A saída padrão e a saída de erro são gravadas nos logs do job.

Há no máximo 2 jobs em execução simultânea. Os demais permanecem em `QUEUED`.

O progresso de jobs executados por processo é estimado pelo tempo decorrido em relação ao timeout, entre 0,1 e 0,9, até a conclusão.

Timeout e cancelamento enviam SIGTERM ao grupo de processos e, se necessário, SIGKILL. O estado final é registrado depois de confirmar que o grupo terminou.

No modo simulado, os jobs usam o executor simulado e não iniciam os comandos reais.

## Eventos

Os jobs publicam `job.queued`, `job.started`, `job.progress` e um evento final como `job.succeeded`, `job.failed`, `job.cancelled` ou `job.timed_out`. Esses eventos são persistidos.

## Recuperação

Na inicialização, jobs que estavam em `QUEUED`, `RUNNING` ou `CANCEL_REQUESTED` passam para `FAILED`, com erro `INTERRUPTED`. Processos filhos registrados desses jobs são encerrados. Jobs concluídos permanecem consultáveis após reinício.

## Retenção

Jobs concluídos são mantidos por até 30 dias e até 1000 registros. Cada job guarda até 2000 linhas de log.

## Comandos

```bash
rice jobs list
rice jobs list --state FAILED
rice jobs status <id>
rice jobs logs <id>
rice jobs cancel <id>
rice jobs types
rice jobs submit network.benchmark
rice jobs submit diagnostics.doctor --wait
```

Métodos da API: `jobs.list`, `jobs.get`, `jobs.status`, `jobs.logs`, `jobs.cancel`, `jobs.submit` e `jobs.types`.
