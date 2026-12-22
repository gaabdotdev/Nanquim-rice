# Relatório de implementação — RICE Island, Etapa 01

Data: 2026-12-21. RICE Core 0.2.0. Versão da ilha: 0.1.0. Branch `customization`, HEAD `51d49a8`. As alterações não foram commitadas.

## 1. Arquitetura

A ilha é uma aplicação Quickshell em `rice-experience/island/`. A máquina de estados, a geometria, as transições, os eventos simulados e as interações ficam em módulos separados. A descrição está em [ARCHITECTURE.md](ARCHITECTURE.md).

## 2. Tecnologia

Quickshell 0.3.0, revisão `b66495fcc5022681b56b61f928c7acbe910e722c`, Qt 6.8.2, QtQuick/QML e Wayland Layer Shell, no Hyprland 0.55.2. Não foi observada incompatibilidade que exigisse outra tecnologia.

## 3. Superfície Wayland

Há um `PanelWindow` por tela-alvo, no nível overlay, com namespace `rice-island`, fundo transparente e `ExclusionMode.Ignore`. A janela ocupa a tela inteira e mantém tamanho fixo. A forma visível da ilha é animada dentro dessa janela.

A máscara de entrada acompanha a ilha: 44 × 44 px em `IDLE` e a superfície visível nos demais estados.

O foco de teclado é `None` em `IDLE` e `COMPACT`, e `OnDemand` em `EXPANDED`.

## 4. State Machine

Os estados públicos são `IDLE`, `COMPACT` e `EXPANDED`. As seis direções funcionam. Solicitações repetidas são idempotentes. Estados inválidos são rejeitados. Uma solicitação durante a animação troca o destino a partir da geometria atual. Detalhes em [STATE-MACHINE.md](STATE-MACHINE.md).

## 5. Geometria

| Estado | Medido em 1920 × 1080 |
|---|---|
| `IDLE` | 30 × 30, raio 15, posição 945, 15 |
| `COMPACT` | 540 × 30, raio 15, posição 690, 15 |
| `EXPANDED` | 600 × 400, raio 26, posição 660, 15 |
| `EXPANDED` com conteúdo alto | 600 × 1050, com rolagem interna e cabeçalho fixo |

As dimensões simuladas de 1366 × 768, 2560 × 1440, 500 × 400 e 800 × 600 estão em [GEOMETRY.md](GEOMETRY.md).

A tela-alvo é definida por `RICE_ISLAND_SCREEN`, pelo monitor focado no início ou pela primeira tela disponível.

## 6. Motion Design

Largura, altura e raio são animados com curvas Bézier cúbicas que começam com aceleração gradual e terminam sem oscilação. As durações são 220, 200, 290, 250, 350 e 320 ms para as seis transições.

O conteúdo compacto aparece quando a cápsula já tem largura suficiente para mostrá-lo inteiro. O conteúdo expandido aparece quando há espaço e, no recolhimento, acompanha a contração da superfície. Detalhes em [MOTION-SPECIFICATION.md](MOTION-SPECIFICATION.md).

## 7. Interações

Clique, rolagem, Escape, clique externo e solicitações programáticas seguem a tabela de [INTERACTIONS.md](INTERACTIONS.md). As interações foram verificadas por IPC. Os registros das interações com eventos reais de entrada, feitas em 2026-12-20, não foram preservados, e esses testes estão classificados como `NOT_TESTED` em [TEST-RESULTS.md](TEST-RESULTS.md).

## 8. Mock Mode

Os comandos `rice island dev` controlam estados, simulações, sequência de transições, cancelamento, conteúdo alto e movimento reduzido. Os eventos simulados incluem volume, notificação, mídia, dispositivo e tarefas do sistema, com prioridades, fila, agrupamento e expiração.

O simulador altera somente o conteúdo e o estado da ilha.

## 9. Performance

| Medição | Valor |
|---|---|
| Inicialização até a resposta de status | 0,390 s |
| CPU em `IDLE` | 0,33% |
| CPU durante transições repetidas | 10,00% |
| Memória residente | 208632 a 210908 KiB |
| Intervalo entre quadros | mediana 13,35 ms, p95 13,65 ms, máximo 15,23 ms |
| 100 transições consecutivas | concluídas no destino em 7,93 s |

O intervalo entre quadros corresponde à frequência de 74,973 Hz do monitor. A execução a 120 FPS não foi medida.

## 10. Testes

| Suíte | Resultado |
|---|---|
| Máquina de estados | 70 aprovados |
| Geometria | 106 aprovados |
| Eventos | 121 aprovados |
| Integração em execução | 54 aprovados |
| Suíte do RICE Core | 267 testes, `OK` |

A matriz completa está em [TEST-RESULTS.md](TEST-RESULTS.md).

## 11. Screenshots

![IDLE](evidence/idle.png)

![COMPACT com volume](evidence/compact-volume.png)

![COMPACT com notificação](evidence/compact-notification.png)

![COMPACT com mídia](evidence/compact-media.png)

![COMPACT com dispositivo](evidence/compact-system.png)

![EXPANDED](evidence/expanded.png)

![EXPANDED com conteúdo alto e rolagem](evidence/expanded-tall-scrolled.png)

Sequências:

- [IDLE → COMPACT](evidence/sequence-idle-to-compact.png)
- [COMPACT → IDLE](evidence/sequence-compact-to-idle.png)
- [IDLE → EXPANDED](evidence/sequence-idle-to-expanded.png)
- [EXPANDED → IDLE](evidence/sequence-expanded-to-idle.png)
- [COMPACT → EXPANDED](evidence/sequence-compact-to-expanded.png)
- [EXPANDED → COMPACT](evidence/sequence-expanded-to-compact.png)
- [Interrupção](evidence/sequence-interruption.png)
- [Eventos consecutivos](evidence/sequence-consecutive-events.png)

Gravação: [transitions.mp4](evidence/transitions.mp4).

## 12. Compatibilidade

| Item | Situação |
|---|---|
| Debian 13, Wayland, Hyprland 0.55.2 | Executado |
| Quickshell 0.3.0 e Qt 6.8.2 | Executado |
| Monitor 1920 × 1080, escala 1,00, 74,973 Hz | Executado |
| Dimensões lógicas 1366 × 768, 2560 × 1440, 500 × 400 e 800 × 600 | Verificadas por simulação |
| Escala diferente de 1,00 | Não observada |
| Vários monitores físicos | Não observado |

## 13. Arquivos criados

Todos em `rice-experience/island/`:

- `README.md`, `VERSION`, `shell.qml`
- `app/main.qml`, `app/shell/IslandWindow.qml`
- `core/statemachine/IslandState.js`, `core/statemachine/StateController.qml`
- `core/transitions/TransitionController.qml`, `core/transitions/MotionTokens.qml`
- `core/geometry/IslandGeometry.js`, `core/geometry/IslandGeometry.qml`
- `core/events/EventModel.js`, `core/events/MockEventController.qml`
- `core/interaction/InteractionController.qml`
- `components/IslandSurface.qml`
- `components/compact/CompactContent.qml`
- `components/expanded/ExpandedContent.qml`
- `components/shared/IslandIcons.qml`, `components/shared/ContentPlaceholder.qml`
- `design/tokens/colors.qml`, `design/tokens/dimensions.qml`, `design/tokens/motion.qml`, `design/tokens/qmldir`
- `scripts/island_cli.py`, `scripts/dev.sh`, `scripts/preview.sh`, `scripts/validate.sh`
- `tests/unit/load.js`, `tests/unit/test_geometry.js`
- `tests/state-machine/test_state_machine.js`
- `tests/events/test_events.js`
- `tests/integration/test_runtime.py`, `tests/integration/last-runtime-results.json`
- `docs/ENVIRONMENT-AUDIT.md`, `docs/ARCHITECTURE.md`, `docs/STATE-MACHINE.md`, `docs/MOTION-SPECIFICATION.md`, `docs/INTERACTIONS.md`, `docs/GEOMETRY.md`, `docs/TESTING.md`, `docs/TEST-RESULTS.md`, `docs/IMPLEMENTATION-REPORT.md`
- `docs/evidence/`: capturas, sequências, gravação, estados e registros de validação

## 14. Arquivos modificados

`core/rice_core/cli/platform_commands.py`: registro do comando `island`, entradas de autocompletar e encaminhamento para `rice-experience/island/scripts/island_cli.py`.

O módulo Kitty, a configuração visual do Hyprland, os atalhos e os serviços do Core não foram alterados.

## 15. Deployment

A ilha é iniciada manualmente com `rice island start` e encerrada com `rice island stop`. Não há inicialização automática.

Backup e instruções de rollback:

```text
/home/gaab/.rice-backups/rice-island-phase01-20261221-083458/
```

O backup contém a versão original de `platform_commands.py`, igual à versão em `HEAD`, a versão modificada, o diff, uma cópia compactada da implementação e `ROLLBACK.md`.

## 16. Limitações

- O conteúdo é demonstrativo e simulado.
- A janela Layer Shell ocupa a tela inteira; a entrada é limitada pela máscara à área da ilha.
- A detecção de clique externo usa `HyprlandFocusGrab` enquanto `EXPANDED` está aberto.
- O movimento reduzido é ativado por variável de ambiente ou comando. A preferência do sistema não é lida automaticamente.
- Há uma ilha para uma tela-alvo.
- Escalas diferentes de 1,00 e múltiplos monitores físicos não foram testados.
- 120 FPS não foi medido.
- As interações com eventos reais de ponteiro e teclado não têm registro preservado da execução de 2026-12-20 e não foram repetidas em 2026-12-21.
- Na verificação de 500 × 400 com conteúdo alto, o painel expandido foi recolhido depois que o contador de clique externo aumentou. A posição do cursor mudou durante essa verificação. A repetição sem conteúdo alto manteve o painel aberto.

## 17. Pendências

- Repetir e preservar os testes com eventos reais de clique, rolagem, Escape, Tab e clique fora da hitbox.
- Verificar escalas diferentes e múltiplos monitores quando esse ambiente estiver disponível.
- As etapas 02 e 03 não foram iniciadas.

## Critérios de conclusão

| Critério | Situação |
|---|---|
| Quickshell validado | Atendido |
| Superfície Wayland persistente | Atendido |
| `IDLE`, `COMPACT` e `EXPANDED` | Atendido |
| Dimensões, centralização e margens | Atendido |
| Seis caminhos de transição | Atendido |
| Animações interruptíveis e geometria contínua | Atendido |
| Clipping | Atendido nas sequências gravadas |
| Clique, rolagem, Escape e clique externo | Atendido por IPC; eventos reais de entrada sem registro preservado |
| Foco preservado | Foco de teclado `None` em `IDLE` e `COMPACT`; restauração do foco após eventos reais sem registro preservado |
| Input region restrita | Atendido pela máscara e pelas medições da região; passagem de clique fora da hitbox sem registro preservado |
| Mock Mode e eventos simulados | Atendido |
| Temporizadores | Atendido |
| Responsividade | Atendida nas dimensões simuladas |
| Testes individuais e integrados | Atendido |
| Evidências visuais | Atendido |
| Performance medida | Atendido |
| Documentação | Atendido |
| Backup e rollback | Atendido |
