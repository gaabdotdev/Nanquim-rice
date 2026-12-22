# Application Backend

A camada de aplicação fica em `core/rice_core/application/`. Ela é independente do transporte e é usada pelo daemon e pela execução local do CLI.

## Arquivos

| Arquivo | Função |
|---|---|
| `operations.py` | Registro das operações, derivado do analisador de argumentos do CLI |
| `service.py` | Execução das operações, normalização do resultado e histórico |
| `legacy.py` | Chamada dos handlers da v0.1 |
| `errors.py` | Erros padronizados |

## Registro de operações

O registro percorre os subcomandos do analisador de argumentos e cria uma operação para cada comando executável. A consulta atual contém 187 operações: 109 consultas e 78 comandos.

Cada operação declara:

- identificador, por exemplo `network.status`;
- prefixo dos argumentos da linha de comando;
- módulo;
- tipo `query` ou `command`;
- classificação: `read-only`, `reversible`, `state-changing`, `privileged` ou `destructive`;
- capacidade exigida;
- necessidade de confirmação;
- timeout declarado, usado como informação do contrato; a execução síncrona não aplica esse valor como limite próprio;
- auditoria;
- indicação `local_only`;
- parâmetros e schema de entrada;
- schema de saída `rice://schemas/operation-result.json`;
- aliases.

`rice operations --json` lista as operações. `rice api operations` consulta a mesma lista pela API.

## Consultas e comandos

Consultas leem informações, como `network.status`, `media.status`, `health` e `workspace.list`. Comandos alteram estado, como `media.next`, `power.set` e `workspace.switch`.

Aliases disponíveis:

| Alias | Operação |
|---|---|
| `network.get_status` | `network.status` |
| `network.connect` | `network.wifi.connect` |
| `network.disconnect` | `network.wifi.disconnect` |
| `media.get_now_playing` | `media.status` |
| `system.health`, `system.get_health` | `health` |
| `system.status` | `status` |
| `desktop.workspaces`, `desktop.get_workspaces` | `workspace.list` |
| `desktop.windows` | `hyprland.windows` |
| `desktop.switch_workspace` | `workspace.switch` |
| `desktop.monitors` | `workspace.monitors` |
| `power.set_profile` | `power.set` |

## Execução

`operation.execute` recebe o identificador e um objeto `arguments`. Os argumentos são validados contra os parâmetros da operação. Argumentos desconhecidos, tipos incompatíveis, valores fora das opções e caracteres de controle são recusados com `INVALID_ARGUMENT`.

`cli.invoke` recebe a lista de argumentos usada pelo CLI. A saída textual ou JSON produzida pelo handler é devolvida em `stdout` e `stderr`, junto com o código de saída. Assim o CLI preserva a apresentação da v0.1.

O resultado de uma operação contém:

```json
{
  "operation": "network.status",
  "ok": true,
  "exit_code": 0,
  "error_code": null,
  "message": null,
  "data": {},
  "stdout": "...",
  "stderr": "",
  "duration_ms": 0.0,
  "correlation_id": "cor_...",
  "request_id": "req_...",
  "backend_version": "0.2.0"
}
```

As execuções são serializadas por um bloqueio dentro do processo, porque os handlers usam a saída padrão do processo.

## Operações locais

Estas operações dependem do terminal do cliente, da entrada padrão ou de acompanhamento contínuo e são executadas no processo do CLI:

`clipboard.copy`, `events`, `logs`, `media.spotify.login`, `network.wifi.connect`, `network.wifi.monitor`, `screenshots.region` e `terminal`.

Pela API, `terminal` aceita somente consultas incluídas em uma lista permitida: ajuda, `status`, `doctor`, `features`, `shortcuts`, `session list`, `panel list`, `panel status`, `quick-access status`, `remote status`, `experience status`, `experience diff`, `experience verify`, `kittens` e `recipes`. Outros argumentos do terminal, incluindo os que executam comandos escolhidos pelo chamador, retornam `FORBIDDEN`.

## Confirmação

Na chamada direta por `operation.execute`, operações que exigem confirmação retornam `CONFIRMATION_REQUIRED` sem `confirmed: true` ou `options.yes: true`. Em `--dry-run`, a confirmação não é exigida.

`cli.invoke` mantém o comportamento de confirmação dos handlers da v0.1, que consideram `--yes`, `--dry-run` e a interação com o terminal.
