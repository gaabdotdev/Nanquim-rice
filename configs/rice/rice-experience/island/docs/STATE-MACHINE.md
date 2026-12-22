# Máquina de estados — RICE Island, Etapa 01

A máquina de estados está em `core/statemachine/IslandState.js`. `core/statemachine/StateController.qml` expõe esse modelo ao QML e emite `transitionRequested` quando uma solicitação muda o destino.

## Estados públicos

```text
IDLE
COMPACT
EXPANDED
```

Propriedades internas do modelo:

| Propriedade | Significado |
|---|---|
| `currentState` | Último estado estável alcançado pela geometria |
| `targetState` | Estado solicitado |
| `previousStableState` | Estado estável anterior |
| `isAnimating` | Indica transição em andamento |
| `activeTransition` | Nome da transição, no formato `ORIGEM->DESTINO` |
| `expandedOrigin` | Estado a partir do qual `EXPANDED` foi solicitado: `IDLE` ou `COMPACT` |
| `transitionCount` | Transições aceitas |
| `interruptionCount` | Solicitações aceitas durante uma animação |
| `ignoredRequests` | Solicitações idempotentes |
| `rejectedRequests` | Solicitações de estado inválido |
| `lastRequest`, `lastResult` | Última solicitação e seu resultado |

O evento compacto ativo fica em `MockEventController.activeEvent`.

## Regras

- Um estado fora da lista pública é rejeitado com `invalid-state`.
- Solicitar novamente o destino atual retorna `idempotent` e não inicia animação.
- Uma solicitação aceita durante uma animação retorna `retargeted` e incrementa `interruptionCount`.
- A animação parte da largura, da altura e do raio atuais.
- Ao entrar em `EXPANDED` a partir de `IDLE` ou `COMPACT`, `expandedOrigin` registra essa origem.
- `settle` atualiza `currentState` quando a geometria alcança o destino.

## Transições

As seis direções são aceitas:

```text
IDLE → COMPACT        COMPACT → IDLE
COMPACT → EXPANDED    EXPANDED → COMPACT
IDLE → EXPANDED       EXPANDED → IDLE
```

`IDLE → EXPANDED` e `EXPANDED → IDLE` são diretas.

## Recolhimento

`collapseTarget` define o destino ao recolher:

- De `EXPANDED`, o destino é `COMPACT` quando há evento compacto ativo ou o estado compacto está mantido pelo modo de desenvolvimento.
- De `EXPANDED`, o destino é `IDLE` quando não há atividade compacta.
- De `COMPACT`, o comando de recolhimento cancela o evento ativo e retorna a `IDLE`.

Enquanto o destino é `EXPANDED`, `MockEventController` estende o prazo do evento ativo. O evento permanece disponível para o retorno a `COMPACT`.

## Eventos que alteram o estado

- Um evento apresentado solicita `COMPACT`, exceto quando o destino é `EXPANDED` ou quando o modo de desenvolvimento mantém um estado forçado.
- O fim do evento solicita `IDLE` quando o destino é `COMPACT` e não há estado forçado.
- `rice island dev state compact` mantém a cápsula aberta com conteúdo demonstrativo.
