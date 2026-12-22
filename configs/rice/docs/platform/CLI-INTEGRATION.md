# Integração do CLI

O CLI continua sendo o comando `rice`. Ele usa a camada de aplicação e, quando possível, envia o comando ao daemon por `cli.invoke`.

## Caminhos de execução

1. Comandos da plataforma são tratados por `core/rice_core/cli/platform_commands.py`.
2. `rice events list` e `rice events subscribe` consultam o Event Engine pela API.
3. Comandos compatíveis são enviados ao daemon. O daemon inicia sob demanda.
4. Se o daemon não responder, o comando executa a camada de aplicação no processo do CLI.
5. No modo simulado, a indisponibilidade do daemon retorna código 3 sem executar a operação real.

Executam localmente, pela mesma camada de aplicação:

- operações marcadas como `local_only`;
- `events` e `logs` da v0.1;
- operações que exigem confirmação quando `--yes` não foi informado e a entrada é um terminal;
- `network benchmark --server`;
- início de gravação de região sem geometria;
- `--help`, `-h` e `--version`;
- comandos com `RICE_BACKEND=local` ou `--local`.

A saída e o código de saída devolvidos pelo daemon são reproduzidos pelo CLI.

## Comandos da plataforma

```bash
rice daemon status|start|stop|restart|logs [--mock]
rice api status|capabilities|methods|operations
rice api call <método> [--params JSON] [--mock]
rice state [categoria] [--refresh] [--mock]
rice events list [--name PREFIXO] [--since SEQUÊNCIA] [--limit N]
rice events subscribe [--name PREFIXO] [--since SEQUÊNCIA] [--duration SEGUNDOS]
rice jobs list|status <id>|logs <id>|cancel <id>|types
rice jobs submit <tipo> [--params JSON] [--timeout S] [--idempotency-key CHAVE] [--wait]
rice workflow list|show <nome>|history
rice workflow execute <nome> [--wait] [--sync] [--idempotency-key CHAVE]
rice observability status|logs|metrics|health
rice observability trace <id>
rice dev mock [start|stop|status|scenarios|scenario|emit|events|reset]
rice operations
rice palette [--list]
rice completion bash|zsh|fish
```

`rice --help` lista esses comandos no texto final. Cada comando aceita `--help`.

A saída JSON usa o envelope da v0.1.

## Modo interativo

`rice` sem argumentos abre o menu de comandos do módulo de terminal quando a entrada e a saída são terminais, preservando o comportamento anterior.

`rice palette` lista as operações do registro, exceto as que começam por `install` e `restore`. Em um terminal com `fzf`, permite selecionar uma operação e a executa. `rice palette --list` apenas lista.

## Completion

```bash
rice completion bash
rice completion zsh
rice completion fish
```

Os três scripts são gerados a partir do registro de operações e dos comandos da plataforma. Para carregar no shell atual:

```bash
source <(rice completion bash)
source <(rice completion zsh)
rice completion fish | source
```

Os scripts não foram instalados nos diretórios de completion do usuário.

## Rollback

```bash
RICE_BACKEND=local rice network status
rice network status --local
```
