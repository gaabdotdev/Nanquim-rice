# Geometria — RICE Island, Etapa 01

As dimensões são pixels lógicos. O cálculo está em `core/geometry/IslandGeometry.js`.

## Dimensões

| Estado | Largura | Altura | Raio | Topo |
|---|---:|---:|---:|---:|
| `IDLE` | 30 | 30 | 15 | 15 |
| `COMPACT` | `min(540, largura da tela − 30)`, mínimo 30 | 30 | 15 | 15 |
| `EXPANDED` | `min(600, largura da tela − 30)`, mínimo 30 | altura do conteúdo, limitada a `altura da tela − 30` | 26 | 15 |

A posição horizontal é `(largura da tela − largura) / 2`. O centro da superfície coincide com o centro da tela em todos os estados.

A superfície expandida cresce para baixo. A margem inferior de segurança é de 15 px. Quando o conteúdo ultrapassa a altura disponível, a altura fica no limite, o cabeçalho permanece fixo e o restante rola dentro de um `Flickable`.

A hitbox de `IDLE` mede 44 × 44 px. Ela não altera o círculo visível.

## Medições no monitor físico

Monitor `HDMI-A-1`, 1920 × 1080, escala 1,00. Valores de `docs/evidence/*-status.json`:

| Estado | Largura × altura | Posição | Centro | Região de entrada |
|---|---|---|---:|---|
| `IDLE` | 30 × 30 | 945, 15 | 960 | 938, 8, 44 × 44 |
| `COMPACT` | 540 × 30 | 690, 15 | 960 | 690, 15, 540 × 30 |
| `EXPANDED` | 600 × 400 | 660, 15 | 960 | 660, 15, 600 × 400 |
| `EXPANDED`, conteúdo alto | 600 × 1050 | 660, 15 | 960 | conteúdo de 1156 px em área visível de 984 px |

## Dimensões simuladas

Os valores abaixo foram obtidos com `RICE_ISLAND_SCREEN_WIDTH` e `RICE_ISLAND_SCREEN_HEIGHT`. O registro está em `docs/evidence/responsiveness.txt`. A janela continua ocupando o monitor físico; essas variáveis alteram as dimensões lógicas usadas no cálculo.

| Tela simulada | IDLE | COMPACT | EXPANDED | EXPANDED com conteúdo alto |
|---|---|---|---|---|
| 1366 × 768 | 30 × 30, centro 683 | 540 × 30 | 600 × 400 | 600 × 738, limite inferior 753, rolável |
| 2560 × 1440 | 30 × 30, centro 1280 | 540 × 30 | 600 × 400 | 600 × 1100, rolável |
| 500 × 400 | 30 × 30, centro 250 | 470 × 30 | 470 × 370 | 470 × 370, rolável |
| 800 × 600 | 30 × 30, centro 400 | 540 × 30 | 600 × 400 | 600 × 570, limite inferior 585, rolável |

Em 1366 × 768, a região de entrada de `IDLE` ficou em x = 661, alinhada ao círculo em x = 668 com a margem de 7 px da hitbox.

O ambiente possui um único monitor físico, com escala 1,00. Outras escalas e outros monitores físicos não foram observados.
