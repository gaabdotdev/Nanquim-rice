# Interações — RICE Island, Etapa 01

As regras estão em `core/interaction/InteractionController.qml`. O ponteiro é recebido por uma `MouseArea` posicionada sobre a região de entrada.

| Ação | Resultado |
|---|---|
| Clique em `IDLE` | `EXPANDED` |
| Clique em `COMPACT` | `EXPANDED` |
| Clique dentro de `EXPANDED` | Permanece em `EXPANDED` |
| Rolagem para baixo em `IDLE` ou `COMPACT` | `EXPANDED` |
| Rolagem para cima em `EXPANDED` | Recolhe para `COMPACT` se houver evento ativo; caso contrário, para `IDLE` |
| Rolagem para cima em `EXPANDED` com conteúdo rolado | Rola o conteúdo para cima |
| Rolagem para baixo em `EXPANDED` com conteúdo rolável | Rola o conteúdo para baixo |
| Escape em `EXPANDED` | Recolhe |
| Clique fora de `EXPANDED` | Recolhe |
| Solicitação por IPC ou CLI | Altera o estado solicitado |

## Rolagem

- O limiar acumulado é 40.
- O intervalo mínimo entre ações aceitas é 280 ms.
- A mudança de direção zera o acumulador.
- O evento de roda é recebido somente pela área interativa da ilha.

## Teclado

Em `EXPANDED`, o foco de teclado é `OnDemand`. As áreas Connectivity, Media, System e Activity aceitam foco por Tab e indicam a área focada com a cor de seleção `#20FFFFFF` e uma borda. Escape usa um atalho da janela e continua disponível depois que o foco passa para uma área interna.

Em `IDLE` e `COMPACT`, o foco de teclado é `None`.

## Acessibilidade

- A superfície informa o papel `Accessible.Pane` e o nome `RICE Island, estado <estado>`.
- O conteúdo compacto informa título e detalhe como texto acessível.
- As áreas expandidas informam nome acessível.
- O texto principal usa `#F5F5F5` sobre `#050505`.
- O volume silenciado mostra o texto `Mudo`, além do ícone.
- O movimento reduzido pode ser ativado por comando ou variável de ambiente.

## Eventos simulados

Tipos aceitos pelo simulador:

```text
volume.changed
volume.muted
notification.received
media.track.changed
media.playback.changed
device.connected
device.disconnected
system.task.completed
system.task.failed
```

Cada evento possui `id`, `type`, `timestamp`, `priority`, `payload`, `duration` e `state`. As prioridades são `LOW`, `NORMAL`, `HIGH` e `CRITICAL`.

Alterações repetidas de volume atualizam o evento ativo e reiniciam seu prazo. Eventos de mídia também são agrupados. Um evento com prioridade igual ou superior à do evento ativo passa a ser exibido, e o anterior aguarda na fila. Um evento de prioridade inferior aguarda na fila.

O temporizador de expiração verifica o evento a cada 50 ms e só funciona enquanto existe evento ativo. O prazo é estendido enquanto o ponteiro está sobre a ilha, enquanto o modo de desenvolvimento mantém `COMPACT` ou enquanto o destino é `EXPANDED`.

O simulador não altera volume, rede, Spotify ou configurações do sistema.
