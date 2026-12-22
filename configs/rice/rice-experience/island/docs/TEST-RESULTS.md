# Resultados dos testes — RICE Island, Etapa 01

Classificação: `PASS`, `FAIL`, `BLOCKED`, `NOT_TESTED`, `NOT_APPLICABLE`.

Validação executada em 2026-12-21. O registro completo está em `evidence/validate.txt`.

## Resumo das suítes

| Suíte | Resultado |
|---|---|
| Máquina de estados | 70 aprovados, 0 falhas |
| Geometria | 106 aprovados, 0 falhas |
| Eventos | 121 aprovados, 0 falhas |
| Compilação de `island_cli.py` | Aprovada |
| Compilação de `platform_commands.py` | Aprovada |
| Sintaxe QML | Aprovada |
| Integração em execução | 54 aprovados, 0 falhas |
| Suíte do RICE Core, `python3 -m unittest discover -s tests -t .` | 267 testes, `OK`, em 173,484 s; registro em `evidence/core-tests.txt` |

## Máquina de estados e transições

| Teste | Resultado | Evidência |
|---|---|---|
| `IDLE → COMPACT` | PASS | Integração; `evidence/sequence-idle-to-compact.png` |
| `COMPACT → IDLE` | PASS | Integração; `evidence/sequence-compact-to-idle.png` |
| `COMPACT → EXPANDED` | PASS | Integração; `evidence/sequence-compact-to-expanded.png` |
| `EXPANDED → COMPACT` | PASS | Integração; `evidence/sequence-expanded-to-compact.png` |
| `IDLE → EXPANDED` | PASS | Integração; `evidence/sequence-idle-to-expanded.png` |
| `EXPANDED → IDLE` | PASS | Integração; `evidence/sequence-expanded-to-idle.png` |
| Solicitação repetida do estado atual é idempotente | PASS | Integração e testes da máquina de estados |
| Estado inválido rejeitado | PASS | Integração e testes da máquina de estados |
| Interrupção mantém geometria contínua entre quadros | PASS | Integração; `evidence/sequence-interruption.png` |
| Interrupção termina no destino solicitado | PASS | Integração |
| Redirecionamento parte de dimensão intermediária | PASS | Integração; na gravação, a forma chegou a 422 × 236 px e voltou por 408 × 221, 368 × 186 e dimensões menores |
| 100 transições consecutivas terminam no destino | PASS | Integração, 7,93 s |

## Geometria

| Teste | Resultado | Evidência |
|---|---|---|
| `IDLE` 30 × 30, raio 15 | PASS | `evidence/idle-status.json`, `evidence/idle.png` |
| `IDLE` centralizado, margem superior de 15 px | PASS | x = 945, y = 15, centro = 960 |
| Hitbox de `IDLE` 44 × 44 | PASS | região de entrada 938, 8, 44 × 44 |
| `COMPACT` 540 × 30, raio 15 | PASS | `evidence/compact-status.json` |
| `COMPACT` centralizado, margem superior de 15 px | PASS | x = 690, y = 15 |
| `EXPANDED` com largura `min(600, largura da tela − 30)` | PASS | `evidence/expanded-status.json`: 600 × 400 |
| `EXPANDED` centralizado e dentro da margem inferior | PASS | x = 660, y = 15 |
| Conteúdo alto limitado pela altura da tela, com rolagem interna | PASS | 600 × 1050; conteúdo 1156 px; área visível 984 px; `evidence/expanded-tall-scrolled.png` mostra o cabeçalho com `expandedScrollY` = 172 |
| 1366 × 768 simulado | PASS | `evidence/responsiveness.txt` |
| 2560 × 1440 simulado | PASS | `evidence/responsiveness.txt` |
| 500 × 400 e 800 × 600 simulados | PASS | `evidence/responsiveness.txt` |
| Escala de monitor diferente de 1,00 | NOT_TESTED | O monitor disponível usa escala 1,00 |
| Mais de um monitor físico | NOT_TESTED | Há um único monitor conectado |
| Mudança física de monitor durante a execução | NOT_TESTED | Há um único monitor conectado |

## Movimento

| Teste | Resultado | Evidência |
|---|---|---|
| Durações das seis transições dentro das faixas especificadas | PASS | 220, 200, 350, 250, 290 e 320 ms |
| Cadência de quadros | PASS | 232 amostras; mediana 13,35 ms; p95 13,65 ms; máximo 15,23 ms |
| 120 FPS | NOT_TESTED | O monitor opera a 74,973 Hz |
| Texto compacto sem corte durante a expansão e o recolhimento | PASS | `evidence/sequence-idle-to-compact.png`, `evidence/sequence-compact-to-idle.png` |
| Conteúdo expandido durante expansão e recolhimento | PASS | Sequências de expansão e recolhimento em `evidence/` |
| Eventos consecutivos atualizam a cápsula | PASS | `evidence/sequence-consecutive-events.png`: volume de 35% a 85%, depois notificação, mídia e dispositivo |
| Movimento reduzido | PASS | Integração: `EXPANDED` alcançado imediatamente |

## Interações

| Teste | Resultado | Evidência |
|---|---|---|
| Clique em `IDLE` abre `EXPANDED`, por IPC | PASS | Integração |
| Clique dentro de `EXPANDED` mantém o estado, por IPC | PASS | Integração |
| Escape recolhe `EXPANDED`, por IPC | PASS | Integração |
| Rolagem para baixo em `IDLE` abre `EXPANDED`, por IPC | PASS | Integração |
| Rolagem para cima em `EXPANDED` recolhe, por IPC | PASS | Integração |
| Rolagem abaixo do limiar é ignorada | PASS | Integração |
| Clique externo recolhe `EXPANDED`, por IPC | PASS | Integração |
| Clique, rolagem, Escape e clique externo com eventos reais de entrada | NOT_TESTED | Os registros da execução com `ydotool`, feita em 2026-12-20, não foram preservados. A repetição não foi feita em 2026-12-21 porque o cursor estava em uso na sessão |
| Escape depois de navegar com Tab | NOT_TESTED | O registro da execução de 2026-12-20 não foi preservado |
| Clique fora da hitbox atravessa para a aplicação abaixo | NOT_TESTED | O registro da execução de 2026-12-20 não foi preservado |

## Eventos simulados

| Teste | Resultado | Evidência |
|---|---|---|
| Dez alterações de volume agrupadas | PASS | Integração: 9 agrupamentos e 10 atualizações |
| Volume agrupado mostra o último valor | PASS | Integração: 100 |
| Evento de volume leva a `COMPACT` | PASS | Integração |
| Evento de dispositivo exibido em `COMPACT` | PASS | Integração; `evidence/compact-system.png` |
| Retorno automático a `IDLE` após o evento | PASS | Integração |
| Fechar `EXPANDED` com evento ativo retorna a `COMPACT` | PASS | Integração |
| Cancelar evento retorna a `IDLE` | PASS | Integração |
| Apresentação de volume, notificação, mídia e sistema | PASS | Capturas `evidence/compact-*.png` |
| Prioridades e fila | PASS | `tests/events/test_events.js` |

## Integração com o sistema

| Teste | Resultado | Evidência |
|---|---|---|
| Inicialização no Hyprland | PASS | `rice island start`; inicialização até a resposta de status em 0,390 s |
| Uma única camada `rice-island` no nível overlay | PASS | `hyprctl layers` |
| Zona exclusiva ignorada | PASS | Integração; área reservada `[0, 0, 0, 0]` |
| `IDLE` e `COMPACT` sem foco de teclado | PASS | Integração: `keyboardFocus` = `none` |
| `EXPANDED` com foco sob demanda | PASS | Integração: `keyboardFocus` = `ondemand` |
| Região de entrada de `COMPACT` igual à cápsula | PASS | Integração |
| Reinicialização do processo | PASS | `rice island restart` voltou a `IDLE`, com uma superfície |
| Encerramento | PASS | `rice island stop` encerrou o processo nas reinicializações |
| Backend do Core indisponível | NOT_APPLICABLE | A ilha da Etapa 01 não consulta o backend do Core |
| Comandos `rice island` | PASS | `rice island status` e `rice island dev` responderam |

## Desempenho

| Medição | Resultado | Evidência |
|---|---|---|
| CPU em `IDLE` | 0,33% e 0,33% | `evidence/performance.txt` |
| CPU durante transições repetidas | 10,00% | `evidence/performance.txt` |
| Memória residente | Entre 208632 e 210908 KiB | `evidence/performance.txt` |
