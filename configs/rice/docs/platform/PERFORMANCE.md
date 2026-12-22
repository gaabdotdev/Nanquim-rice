# Desempenho

As medições estão em [PERFORMANCE-REPORT.md](PERFORMANCE-REPORT.md).

## Decisões de consumo

- O daemon inicia sob demanda pelo CLI e, quando iniciado por ele, encerra após 900 segundos sem atividade, sem conexões e sem jobs ativos.
- Os snapshots são atualizados quando consultados e quando expiram ou são invalidados por eventos. Não há consulta periódica de CPU, temperatura ou bateria pelo State Engine.
- A ponte de eventos acompanha o arquivo JSONL da v0.1 a cada 0,5 segundo.
- Jobs simultâneos: no máximo 2.
- Filas de assinantes: 256 mensagens.
- Eventos em memória: 2000.
- Mensagens: até 1 MiB.
- Conexões: até 32.
- O banco possui limites de retenção e tamanho de 64 MiB.
- As unidades systemd não são habilitadas automaticamente.

## Medição

```bash
RICE_PERFORMANCE_OUTPUT=/tmp/rice-performance.json \
  python3 -m unittest tests.performance.test_platform_performance -v
```

Os testes registram os valores observados. Eles não impõem metas de tempo.
