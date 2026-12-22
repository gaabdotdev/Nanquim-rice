# Movimento — RICE Island, Etapa 01

## Continuidade

A largura, a altura e o raio pertencem à mesma superfície. A posição horizontal é recalculada a partir da largura atual, então o centro permanece fixo. O topo permanece em 15 px.

`core/transitions/TransitionController.qml` anima essas três propriedades com `NumberAnimation` e `Easing.BezierSpline`. Cada nova solicitação interrompe as animações em andamento e define o valor inicial como o valor atual da propriedade. O destino pode mudar durante o movimento sem reiniciar a partir do estado inicial.

## Durações

Definidas em `design/tokens/motion.qml`. A validação de 2026-12-21 leu os mesmos valores em `lastDuration`.

| Transição | Duração configurada | Faixa da especificação |
|---|---:|---:|
| `IDLE → COMPACT` | 220 ms | 200–240 ms |
| `COMPACT → IDLE` | 200 ms | 180–220 ms |
| `COMPACT → EXPANDED` | 290 ms | 260–320 ms |
| `EXPANDED → COMPACT` | 250 ms | 220–280 ms |
| `IDLE → EXPANDED` | 350 ms | 320–380 ms |
| `EXPANDED → IDLE` | 320 ms | 280–350 ms |

Quando uma transição é interrompida, a duração é multiplicada por um fator proporcional à distância restante, limitado entre 0,5 e 1.

## Curvas

Formato do Qt: `c1x, c1y, c2x, c2y, fimX, fimY`. O primeiro ponto de controle tem y = 0, para que o movimento comece com aceleração gradual. As curvas terminam no destino sem ultrapassá-lo.

| Curva | Pontos | Uso |
|---|---|---|
| Firme | `0.40, 0.0, 0.20, 1.0, 1.0, 1.0` | Demais propriedades e transições |
| Antecipada | `0.34, 0.0, 0.18, 1.0, 1.0, 1.0` | Largura em `IDLE → EXPANDED` e `COMPACT → EXPANDED` |
| Acompanhamento | `0.48, 0.0, 0.24, 1.0, 1.0, 1.0` | Altura na expansão para `EXPANDED`; largura em `EXPANDED → IDLE` |
| Recolhimento | `0.36, 0.0, 0.24, 1.0, 1.0, 1.0` | Altura em `EXPANDED → IDLE` e `EXPANDED → COMPACT` |

Na expansão para o painel, a largura avança um pouco antes da altura. As duas propriedades usam a mesma duração e começam juntas.

Amostras de `IDLE → COMPACT`, registradas em quadros consecutivos de aproximadamente 13 ms: 30; 34,2; 51,0; 83,8; 139,8; 223,7; 302,0; 365,3; 416,5; 451,8; 478,5 px.

## Conteúdo

A visibilidade do conteúdo depende da geometria atual, em `components/IslandSurface.qml`.

- O conteúdo compacto mantém a largura final da cápsula e fica centralizado. Sua opacidade cresce quando a largura passa de 91% para 98,5% da largura compacta. Ele desaparece quando a altura cresce de 34 para 78 px.
- Na expansão, o conteúdo expandido aparece quando a largura passa de 90% para 98,5% da largura expandida e a altura oferece espaço.
- No recolhimento a partir de `EXPANDED`, o conteúdo acompanha a largura da superfície com escala uniforme, limitada a no mínimo 0,72. A opacidade diminui conforme a largura e a altura deixam de oferecer espaço.
- As quatro áreas do painel entram com pequena defasagem, controlada por `expandedStagger`.

O conteúdo fica dentro da camada recortada pelo contorno da superfície.

## Movimento reduzido

Com `RICE_ISLAND_REDUCED_MOTION=1` ou `rice island dev reduced-motion on`, a geometria vai diretamente ao destino. A integração confirmou que `EXPANDED` foi alcançado imediatamente com essa opção.

A preferência de movimento do sistema não é lida automaticamente. A opção é controlada pela variável de ambiente ou pelo comando.
