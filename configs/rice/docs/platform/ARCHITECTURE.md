# Arquitetura da plataforma RICE v0.2.0

## Organização

A plataforma é um monolito modular. Os componentes compartilham um processo, o `rice-daemon`, e reutilizam os módulos existentes.

```text
CLI  ·  SDK Python  ·  SDK TypeScript  ·  futuras interfaces
                         │
             JSON-RPC 2.0 em socket Unix
                         │
                   rice-daemon
                         │
              core/rice_core/platform.py
                         │
        Application Service e registro de operações
                         │
   State · Events · Jobs · Capabilities · Workflows
   Providers · Observability · Persistence
                         │
        handlers da v0.1 e dos 14 módulos
                         │
 NetworkManager · MPRIS · Hyprland IPC · systemd · Linux
```

O modo simulado substitui a execução dos módulos por fixtures. Ele roda em outro processo do mesmo executável, com `--mock`.

## Camadas

| Camada | Responsabilidade | Arquivos |
|---|---|---|
| Clientes | CLI, SDK Python e SDK TypeScript | `core/rice_core/cli/`, `shared/sdk/` |
| Transporte | Socket Unix, framing, JSON-RPC, conexões | `core/rice_core/daemon/server.py`, `core/rice_core/rpc/` |
| Aplicação | Registro de operações, validação, execução e resultados | `core/rice_core/application/` |
| Engines | Estado, eventos, jobs, permissões, workflows, observabilidade | `core/rice_core/state/`, `events/`, `jobs/`, `capabilities/`, `workflows/`, `observability/` |
| Domínio | Regras dos módulos da v0.1 | `modules/*/python/`, `core/rice_core/` |
| Infraestrutura | SQLite e providers | `core/rice_core/persistence/`, `core/rice_core/providers/` |

## Fluxo de uma operação

1. O cliente envia uma requisição JSON-RPC, ou o CLI envia `cli.invoke` com os argumentos da linha de comando.
2. O servidor valida o formato, aplica o limite de requisições e cria um identificador de correlação.
3. O método é localizado na tabela de métodos de `Platform`.
4. Para uma operação de domínio, o registro identifica a operação e converte os argumentos em argumentos da linha de comando.
5. O Permission Engine verifica a capacidade e a confirmação.
6. O Application Service executa o handler existente da v0.1 e captura a saída.
7. O resultado normalizado contém o envelope da v0.1, o código de saída, a duração e o identificador de correlação.
8. A execução é registrada no histórico, nas métricas, no log e, quando aplicável, na auditoria.

## Compatibilidade com a v0.1

- Os comandos existentes continuam usando os mesmos handlers.
- O envelope JSON `ok`, `command`, `exit_code`, `message` e `data` permanece.
- Os códigos de saída 0, 1, 2, 3, 4 e 5 permanecem.
- Os eventos mantêm `id`, `name`, `source`, `timestamp` e `payload`.
- O arquivo `$XDG_STATE_HOME/rice/events/events.jsonl` e o socket `$XDG_RUNTIME_DIR/rice/events.sock` continuam em uso. O daemon importa os eventos publicados por eles.
- `rice` sem argumentos mantém o menu do módulo de terminal quando a entrada e a saída são terminais.
- `RICE_BACKEND=local` e `--local` executam sem o daemon.

## Limites

- As capacidades restringem solicitações feitas pela API. Processos com o mesmo UID podem acessar o socket e os arquivos do usuário.
- Os providers informam disponibilidade e seleção. A execução das operações continua nos handlers dos módulos, que chamam as ferramentas externas.
- A interface gráfica não faz parte desta versão.
