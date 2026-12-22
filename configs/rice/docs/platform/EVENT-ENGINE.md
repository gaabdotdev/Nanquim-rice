# Event Engine

O Event Engine fica em `core/rice_core/events/engine.py`. Ele reutiliza a validação de nomes e o arquivo JSONL da v0.1.

## Evento

```json
{
  "id": "evt_example",
  "sequence": 1042,
  "name": "media.track.changed",
  "schema_version": "1",
  "occurred_at": "2026-12-20T20:00:00+00:00",
  "timestamp": "2026-12-20T20:00:00+00:00",
  "source": "media",
  "correlation_id": "req_example",
  "payload": {}
}
```

`id`, `name`, `source`, `timestamp` e `payload` são os campos da v0.1. O payload passa pela redação de dados sensíveis.

Eventos com nome inválido são rejeitados e contados em `rejected`.

## Sequência e deduplicação

Cada evento aceito recebe uma sequência crescente. A sequência é gravada nas preferências do SQLite e continua após reinício.

Um evento é descartado como duplicado quando:

- o mesmo `id` já foi visto entre os últimos 5000 identificadores;
- o mesmo nome, a mesma origem e o mesmo payload ocorreram nos últimos 0,25 segundos.

## Memória e persistência

Os últimos 2000 eventos ficam em memória.

Somente estes eventos são gravados no SQLite:

- `network.connected` e `network.disconnected`;
- `battery.low`;
- `system.service.failed`;
- `session.locked` e `session.unlocked`;
- `context.changed`;
- `power.profile.changed`;
- eventos com prefixo `job.`, `workflow.`, `provider.` e `daemon.`.

A retenção mantém até 5000 eventos persistidos e remove eventos com mais de 30 dias.

## Assinaturas

`events.subscribe` aceita `names` ou `prefixes`, `name` e `since`. Sem filtro, recebe todos os eventos. O filtro corresponde ao nome exato ou ao prefixo.

A resposta contém `subscription_id`, `prefixes`, `sequence`, `replayed` e `gap`.

Os eventos chegam como notificações `events.event`.

Com `since`, a assinatura reenvia eventos posteriores ao cursor, combinando a memória e os eventos persistidos. Se eventos anteriores não estiverem mais retidos, ou se o cursor for maior que a sequência atual, a assinatura informa uma lacuna. A notificação correspondente é `events.gap`.

`events.unsubscribe` remove a assinatura pelo `subscription_id`.

## Assinantes lentos

Cada assinatura possui fila de 256 mensagens. Quando a fila enche, mensagens antigas são descartadas e uma mensagem de lacuna registra o motivo `assinante lento; mensagens antigas foram descartadas`. O contador `subscriber_dropped` aparece em `events.status`.

## Integração com os eventos da v0.1

`LegacyEventBridge` lê o arquivo `$XDG_STATE_HOME/rice/events/events.jsonl` a cada 0,5 segundo e conecta ao socket `$XDG_RUNTIME_DIR/rice/events.sock` quando ele existe. Os adaptadores da v0.1 publicam eventos de:

- Hyprland IPC;
- D-Bus: MPRIS, NetworkManager, UPower, perfis de energia, systemd, notificações e sessão;
- udev.

O observador da v0.1 é o serviço `rice-events.service`. A ponte importa eventos produzidos por ele. A deduplicação por identificador evita importar o mesmo evento pelo arquivo e pelo socket.

`events.status` informa o estado da ponte em `bridge`.

O modo simulado não inicia a ponte e usa eventos emitidos pelas fixtures.

## Comandos

```bash
rice events list
rice events list --name media. --limit 20
rice events subscribe
rice events subscribe --name network. --duration 10
rice events subscribe --since 100
```

Os comandos da v0.1 `rice events`, `rice events status`, `rice events watch` e `rice events follow` continuam disponíveis.
