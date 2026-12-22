# Módulo system-health

Diagnóstico de CPU, GPU, memória, armazenamento, bateria e sensores, a partir de interfaces do kernel e de ferramentas instaladas.

```bash
rice health
rice health cpu
rice health gpu
rice health memory
rice health storage
rice health battery
rice health temperatures
rice health report
rice health --json
```

A GPU é identificada pelo sysfs e pelo driver em uso. Métricas indisponíveis aparecem como indisponíveis.

SMART depende de `smartmontools`, que não está instalado. As consultas são somente leitura. Nenhum teste de disco é iniciado.

`rice health report` salva o relatório em `$XDG_STATE_HOME/rice/health/`.
