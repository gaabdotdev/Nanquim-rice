# Workflow Engine

O Workflow Engine executa definições declarativas em YAML. O código fica em `core/rice_core/workflows/engine.py`. As definições ficam em `modules/context-manager/workflows/`.

## Definições incluídas

| Workflow | Etapas |
|---|---|
| `development-start` | `context.show` do perfil development, `doctor` do módulo terminal, `terminal status`, `terminal session list` e `context.status` |
| `homelab-check` | `network.status`, `network.routes`, `network.dns`, `network.diagnose` e `network.report` |
| `system-audit` | `status`, `services.status`, `config.validate`, `doctor` somente com problemas e `security.audit` |

`development-start` consulta o ambiente e as sessões. Ele não prepara o Mise, não cria sessão do Kitty e não inicia aplicativos.

`homelab-check` consulta rotas, DNS e conectividade pelos comandos de rede existentes. Ele não possui uma etapa separada de descoberta de hosts.

## Formato

Campos do workflow: `name`, `version`, `description`, `timeout` e `steps`.

Campos da etapa: `id`, `operation`, `arguments`, `depends_on`, `description`, `on_failure`, `condition`, `compensation` e `timeout`.

Cada etapa chama uma operação registrada. Campos desconhecidos, operações desconhecidas e campos `shell`, `command`, `script` ou `exec` invalidam a definição.

`depends_on` e `condition.step` precisam indicar etapas anteriores. `on_failure` aceita `stop` ou `continue`. A condição compara `exit_code` ou `ok` de uma etapa anterior.

O nome do workflow aceita letras minúsculas, números e hífen. Caminhos com `..` são recusados, e links simbólicos não são carregados.

## Execução

As etapas são executadas na ordem do arquivo.

- Uma etapa cuja dependência não terminou com sucesso, ou cuja condição não foi atendida, recebe `SKIPPED`.
- Uma falha com `on_failure: stop` encerra a execução com `FAILED`.
- Uma falha com `on_failure: continue` produz `COMPLETED_WITH_ERRORS` se nenhuma falha interromper a execução.
- O timeout do workflow é verificado antes de cada etapa. Se for excedido, o estado é `TIMED_OUT`.
- O cancelamento é verificado antes de cada etapa. Uma etapa em andamento termina antes que o cancelamento seja observado.
- O campo `timeout` de uma etapa é aceito pela validação, mas não é aplicado individualmente. O limite aplicado é o timeout do workflow e o timeout do job.
- Cada etapa publica `workflow.step.finished`.
- O progresso do job acompanha as etapas concluídas.

Quando a execução termina com `FAILED`, `CANCELLED` ou `TIMED_OUT`, as compensações declaradas nas etapas concluídas são executadas em ordem inversa. O resultado informa que somente compensações declaradas foram executadas e que operações externas não são revertidas como transação.

Uma chave de idempotência que já tenha execução `SUCCEEDED` do mesmo workflow devolve o resultado anterior com `idempotent_replay: true`.

Por padrão, `workflows.execute` cria um job `workflow.execute`. Com `async: false`, executa de forma síncrona.

`rice workflow execute` envia `confirmed: true`. As etapas usam essa confirmação ao chamar operações que exigem confirmação.

## Histórico

As execuções são gravadas em `workflow_runs`. A retenção mantém até 500 execuções.

## Comandos

```bash
rice workflow list
rice workflow show system-audit
rice workflow execute system-audit --wait
rice workflow execute homelab-check --sync
rice workflow history
```
