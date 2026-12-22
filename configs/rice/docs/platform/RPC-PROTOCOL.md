# Protocolo JSON-RPC sobre socket Unix

## Transporte

O transporte é um socket Unix de fluxo, `SOCK_STREAM`. Não há escuta TCP. O caminho padrão é `$XDG_RUNTIME_DIR/rice/rice.sock`. `RICE_API_SOCKET` altera o caminho do daemon do sistema no cliente.

O modo simulado usa `$XDG_RUNTIME_DIR/rice/mock/rice.sock`.

## Framing

Cada mensagem é um documento JSON em UTF-8, em uma única linha, terminada por `\n`.

```text
{"jsonrpc":"2.0","id":1,"method":"rpc.ping","params":{}}\n
{"jsonrpc":"2.0","id":1,"result":{"pong":true}}\n
```

O limite é 1 MiB, 1.048.576 bytes, por mensagem. Uma mensagem maior recebe erro `INVALID_REQUEST` e a conexão é encerrada. Uma resposta maior que o limite é substituída por um erro `INTERNAL_ERROR`.

## Mensagens

Requisição:

```json
{"jsonrpc": "2.0", "id": 1, "method": "network.status", "params": {}}
```

O `id` pode ser texto, número ou `null`. Uma mensagem sem o campo `id` é uma notificação e não recebe resposta.

Resposta de sucesso:

```json
{"jsonrpc": "2.0", "id": 1, "result": {}}
```

Resposta de erro:

```json
{"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "...",
 "data": {"code": "NOT_FOUND", "message": "...", "context": {}, "recoverable": false}}}
```

Notificações enviadas pelo servidor durante uma assinatura:

```json
{"jsonrpc": "2.0", "method": "events.event",
 "params": {"subscription_id": "sub_...", "event": {}, "replay": false}}
```

```json
{"jsonrpc": "2.0", "method": "events.gap", "params": {"subscription_id": "sub_...", "reason": "..."}}
```

## Lotes

Um lote é um array JSON de requisições na mesma linha. O limite é 50 requisições. Um lote vazio ou maior que o limite retorna erro -32600. A resposta de um lote é um array com as respostas das requisições que possuem `id`.

## Conexões e limites

- Até 32 conexões simultâneas. Acima disso, a conexão recebe `RATE_LIMITED` e é fechada.
- Cada conexão aceita 100 requisições por segundo, com rajada de 200. O excesso retorna `RATE_LIMITED`.
- Uma conexão sem dados por 3600 segundos é encerrada.
- Conexões de UID diferente do processo são fechadas após a verificação de `SO_PEERCRED`.
- A desconexão de um cliente remove suas assinaturas e não encerra o daemon.
- JSON inválido retorna -32700 e a conexão continua disponível para a próxima linha.

## Versão e reconexão

`rpc.hello` aceita `api_version` e `protocol_version`. Versões incompatíveis retornam `INCOMPATIBLE_VERSION`.

Os clientes Python e TypeScript possuem `reconnect`. Depois de reconectar, uma assinatura pode informar `since` com a última sequência recebida para recuperar eventos retidos. Consulte [EVENT-ENGINE.md](EVENT-ENGINE.md).

## Cancelamento

`rpc.cancel` informa que o cancelamento de operações assíncronas usa `jobs.cancel`. Requisições síncronas não são canceladas individualmente.
