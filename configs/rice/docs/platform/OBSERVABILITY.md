# Observabilidade

A observabilidade fica em `core/rice_core/observability/engine.py`. Ela usa arquivos e banco locais. Não há coletor externo.

## Logs

Os logs usam JSON Lines em `$XDG_STATE_HOME/rice/logs/rice.log`, o mesmo arquivo da v0.1. Os registros da plataforma incluem nível, mensagem, módulo, operação, `request_id`, `correlation_id`, duração, status e código de erro, quando disponíveis.

Mensagens e campos passam pela redação de credenciais de `core/rice_core/security/redaction.py`.

## Métricas

As métricas ficam na memória do processo do daemon:

- `rpc_requests_total` e `rpc_errors_total`;
- `rpc_latency_ms` por método;
- `rpc_rejected_total`;
- `events_published_total`, `events_duplicate_total` e `events_rejected_total`;
- `event_subscriptions` e tamanho da fila de jobs;
- `jobs_submitted_total`, `jobs_finished_total` e `job_duration_ms`;
- `operations_total`, `operation_duration_ms` e `state_query_ms`.

Histogramas informam quantidade, mínimo, média, p50, p95 e máximo das últimas 500 amostras.

`observability.metrics` inclui o uso do processo: PID, memória RSS, tempo de CPU e número de threads, lidos de `/proc`.

As métricas reiniciam quando o daemon reinicia.

A disponibilidade dos providers é consultada em `providers.health` e em `observability.health`.

## Tracing

Cada requisição recebe um identificador de correlação. O cliente pode informar `params._meta.correlation_id`.

Uma operação executada pela API registra os spans:

```text
api.gateway
  application.use_case
    domain.module
      provider.adapter
```

Os spans são gravados na tabela `traces`, com identificador, pai, início, duração, status e atributos. A retenção mantém até 2000 traces.

A instrumentação é local. O projeto não instala o SDK nem um coletor OpenTelemetry.

## Saúde

`observability.health` verifica integridade do banco, disponibilidade dos providers, sequência de eventos e UID do processo. Providers indisponíveis aparecem como `NOT_AVAILABLE` e não tornam o estado geral `ERROR`.

## Comandos

```bash
rice observability status
rice observability logs
rice observability logs --module daemon
rice observability metrics
rice observability trace <id>
rice observability health
```
