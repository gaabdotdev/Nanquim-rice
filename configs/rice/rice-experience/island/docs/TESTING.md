# Testes — RICE Island, Etapa 01

## Execução

```bash
bash rice-experience/island/scripts/validate.sh
```

| Suíte | Arquivo | Execução |
|---|---|---|
| Máquina de estados | `tests/state-machine/test_state_machine.js` | Node.js |
| Geometria | `tests/unit/test_geometry.js` | Node.js |
| Eventos | `tests/events/test_events.js` | Node.js |
| Integração em execução | `tests/integration/test_runtime.py` | IPC do Quickshell, com a ilha em execução |

`tests/unit/load.js` carrega as bibliotecas JavaScript do QML no Node.js depois de remover a diretiva `.pragma library`.

A integração grava `tests/integration/last-runtime-results.json`.

## Cobertura

- Máquina de estados: seis transições, estado anterior, origem do estado expandido, interrupção, idempotência, estados inválidos, destino do recolhimento e 100 solicitações.
- Geometria: dimensões dos três estados, centralização, margens, limites de telas menores, altura máxima e hitbox.
- Eventos: tipos, campos, fixtures, prioridades, fila, agrupamento, expiração e cancelamento.
- Integração: geometria observada no Hyprland, região de entrada, foco de teclado, zona exclusiva, transições, interrupção, durações, interações por IPC, eventos, movimento reduzido e 100 transições consecutivas.
- Sintaxe QML: `qmllint`, considerando erros de sintaxe. As importações do Quickshell não são resolvidas pelo `qmllint`; o carregamento real é verificado pela execução da ilha.

## Evidências

Os arquivos ficam em `docs/evidence/`:

- Capturas dos estados: `idle.png`, `compact-volume.png`, `compact-notification.png`, `compact-media.png`, `compact-system.png`, `expanded.png`, `expanded-tall.png` e `expanded-tall-scrolled.png`.
- Estado registrado junto das capturas: arquivos `*-status.json`.
- Gravação das transições: `transitions.mp4`, com a região superior central de 800 × 440 px, a 75 quadros por segundo.
- Visão geral da gravação: `transitions-contact-sheet.png`.
- Sequências: `sequence-idle-to-compact.png`, `sequence-compact-to-idle.png`, `sequence-idle-to-expanded.png`, `sequence-expanded-to-idle.png`, `sequence-compact-to-expanded.png`, `sequence-expanded-to-compact.png`, `sequence-interruption.png` e `sequence-consecutive-events.png`.
- Ordem dos comandos da gravação: `transition-timeline.json`.
- Amostras de quadros: `transition-samples.json`.
- Validação: `validate.txt`.
- Responsividade: `responsiveness.txt`.
- Desempenho: `performance.txt`.
- Suíte do RICE Core: `core-tests.txt`.

As capturas foram feitas sobre uma camada temporária de fundo neutro, cor `#30343a`, no nível top, com namespace `rice-island-evidence-background`. Essa camada serviu apenas para manter o fundo das evidências uniforme e não faz parte da ilha.

Os resultados classificados estão em [TEST-RESULTS.md](TEST-RESULTS.md).
