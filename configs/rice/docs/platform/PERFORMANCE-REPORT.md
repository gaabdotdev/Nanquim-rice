# Relatório de desempenho — RICE Platform v0.2.0

Data: 20 de dezembro de 2026.

As medições foram produzidas por `tests/performance/test_platform_performance.py` em ambiente isolado. Os testes registram os valores observados e não impõem metas de tempo.

## Medições sem instrumentação de cobertura

Primeira medição, salva em `/tmp/rice-v02-results/performance.json`:

| Medição | Amostras | Mediana | Mínimo | p95 | Máximo |
|---|---:|---:|---:|---:|---:|
| `rpc.ping` | 200 | 0,131 ms | 0,121 ms | 0,198 ms | 0,327 ms |
| `network.status` pela API | 10 | 111,371 ms | 107,862 ms | 123,114 ms | 123,114 ms |
| `modules list` pela API | 10 | 86,642 ms | 85,263 ms | 112,247 ms | 112,247 ms |
| Estado de rede em cache | 50 | 0,153 ms | 0,145 ms | 0,244 ms | 0,272 ms |
| Estado de rede atualizado | 10 | 111,544 ms | 108,734 ms | 116,744 ms | 116,744 ms |
| Publicação de evento com assinante | 500 | 0,019 ms | 0,011 ms | 0,026 ms | 0,172 ms |
| Resposta de submissão de job | 5 | 0,634 ms | 0,397 ms | 1,323 ms | 1,323 ms |
| Escrita de preferência no SQLite | 200 | 0,017 ms | 0,016 ms | 0,020 ms | 0,056 ms |
| Leitura de preferência no SQLite | 200 | 0,006 ms | 0,006 ms | 0,006 ms | 0,035 ms |
| `rice --version` | 5 | 157,035 ms | 154,963 ms | 159,448 ms | 159,448 ms |
| `modules list` pelo CLI via daemon | 5 | 242,712 ms | 239,230 ms | 252,179 ms | 252,179 ms |
| `modules list` pelo CLI local | 5 | 246,343 ms | 240,127 ms | 253,014 ms | 253,014 ms |
| Health check dos providers | 5 | 2,034 ms | 1,858 ms | 4,502 ms | 4,502 ms |
| `media.status` | 3 | 71,179 ms | 69,710 ms | 73,099 ms | 73,099 ms |
| `desktop.workspaces` | 3 | 66,382 ms | 63,747 ms | 67,755 ms | 67,755 ms |
| `system.health` | 3 | 396,606 ms | 395,701 ms | 398,251 ms | 398,251 ms |
| `power.status` | 3 | 399,213 ms | 390,998 ms | 407,663 ms | 407,663 ms |

| Medição única | Valor |
|---|---:|
| Inicialização do daemon até a resposta de ping | 192,405 ms |
| `startup_ms` informado pelo daemon | 0,141 ms |
| Duração total do job simulado `network.benchmark` | 1624,578 ms |
| CPU do daemon em repouso | 0,0% |
| RSS do daemon em repouso | 45860 KiB |
| RSS do daemon simulado | 32292 KiB |

`startup_ms` informado pelo daemon mede o trecho interno de inicialização e inclui o tempo desde `RICE_DAEMON_SPAWNED_AT` quando essa variável existe. A inicialização até o primeiro ping mede o processo desde o início pelo teste.

Segunda medição sem instrumentação, registrada na execução da suíte que durou 174,200 s:

| Medição | Valor |
|---|---:|
| Inicialização do daemon até a resposta de ping | 191,89 ms |
| `startup_ms` informado pelo daemon | 0,143 ms |
| Mediana de `rpc.ping` | 0,131 ms |
| Mediana de `network.status` pela API | 111,524 ms |
| Mediana de `modules list` pela API | 85,508 ms |
| Mediana do estado de rede em cache | 0,154 ms |
| Mediana do estado de rede atualizado | 110,973 ms |
| Mediana da publicação de evento com assinante | 0,019 ms |
| Mediana da resposta de submissão de job | 0,650 ms |
| Duração total do job simulado `network.benchmark` | 1623,74 ms |
| Mediana de escrita no SQLite | 0,016 ms |
| Mediana de leitura no SQLite | 0,006 ms |
| Mediana de `rice --version` | 155,487 ms |
| Mediana de `modules list` pelo CLI via daemon | 243,205 ms |
| Mediana de `modules list` pelo CLI local | 247,784 ms |
| Mediana do health check dos providers | 1,900 ms |
| Mediana de `media.status` | 72,006 ms |
| Mediana de `desktop.workspaces` | 72,582 ms |
| Mediana de `system.health` | 395,882 ms |
| Mediana de `power.status` | 395,998 ms |
| CPU do daemon em repouso | 0,2% |
| RSS do daemon em repouso | 45848 KiB |
| RSS do daemon simulado | 32316 KiB |

## Medição com instrumentação

A execução final da suíte usou `trace` para medir cobertura. Essa instrumentação aumentou os tempos. Os valores abaixo mostram esse efeito e não representam o consumo normal.

| Medição | Valor com instrumentação |
|---|---:|
| Inicialização do daemon até a resposta de ping | 495,686 ms |
| Mediana de `rpc.ping` | 0,349 ms |
| Mediana de `rice --version` | 856,124 ms |
| Mediana de `modules list` pelo CLI via daemon | 1328,340 ms |
| CPU do daemon em repouso | 12,199% |
| RSS do daemon em repouso | 53324 KiB |
| RSS do daemon simulado | 39448 KiB |

## Leitura dos resultados

- A consulta de estado de rede em cache teve mediana de 0,153 ms. A atualização desse estado teve mediana de 111,544 ms, próxima da consulta `network.status`, com mediana de 111,371 ms.
- `modules list` pelo CLI via daemon teve mediana de 242,712 ms. A execução local teve mediana de 246,343 ms.
- O daemon em repouso usou entre 0,0% e 0,2% de CPU nas medições sem instrumentação, com RSS de aproximadamente 45 MiB.
- Não havia baseline de desempenho da v0.1 para a inicialização do CLI registrado nesta comparação. Os valores acima são a baseline medida da v0.2.0 neste ambiente.

## Controles de consumo implementados

- O daemon iniciado pelo CLI encerra após 900 segundos sem atividade, sem conexões abertas e sem jobs ativos.
- Os snapshots são atualizados sob consulta.
- A ponte de eventos lê o arquivo JSONL da v0.1 a cada 0,5 segundo.
- No máximo 2 jobs executam ao mesmo tempo.
- Cada assinatura de eventos possui fila de 256 mensagens.
- Até 2000 eventos ficam em memória.
- Cada mensagem tem limite de 1 MiB.
- Até 32 conexões simultâneas são aceitas.
- O banco possui limite de 64 MiB e políticas de retenção.
- As unidades systemd não são habilitadas automaticamente.

## Armazenamento observado

No ambiente isolado `/tmp/rice-v02-8SN8/state/rice/platform/`, às 21:07:

| Arquivo | Tamanho | Permissão |
|---|---:|---|
| `rice.db` | 250 kB | 0600 |
| `rice.db-wal` | 4,1 MB | 0600 |
| `rice.db-shm` | 33 kB | 0600 |

O arquivo WAL é reduzido por `PRAGMA wal_checkpoint(TRUNCATE)` quando a conexão do banco é fechada.
