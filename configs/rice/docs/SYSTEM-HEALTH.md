# Saúde do sistema

O módulo `system-health` lê informações do kernel, do sysfs, do lm-sensors e das ferramentas disponíveis. As consultas são somente de leitura.

```bash
rice health
rice health cpu
rice health gpu
rice health memory
rice health storage
rice health battery
rice health temperatures
rice health report
rice health report --json
```

`rice health report` salva o relatório em `$XDG_STATE_HOME/rice/health/`.

## Valores observados

| Componente | Observação |
|---|---|
| CPU | AMD Ryzen 5 5500, 6 núcleos, 12 threads, driver `amd-pstate-epp`, governador `performance` |
| Temperatura da CPU | k10temp Tctl, cerca de 51 °C |
| GPU | AMD Navi 33, Radeon RX 7600, driver `amdgpu`, VRAM total de 8176 MiB |
| Temperaturas da GPU | edge, junction e mem, entre 28 °C e 30 °C |
| Memória | cerca de 31 GiB; uso, disponível, cache, swap e pressão de memória lidos de `/proc/meminfo` e `/proc/pressure/memory` |
| Armazenamento | `/dev/sda`, EGON T2 240G, SATA; raiz com 80% de uso |
| SMART | indisponível, porque `smartmontools` não está instalado |
| NVMe | nenhum dispositivo NVMe |
| Bateria | nenhuma bateria |
| Sensores | k10temp, acpitz e amdgpu |

Quando um sensor ou uma ferramenta não está disponível, o resultado informa `NOT_AVAILABLE` e o motivo. Nenhum valor é estimado nesse caso.

O SMART pode exigir permissão de leitura do dispositivo. O módulo não eleva privilégios automaticamente.
