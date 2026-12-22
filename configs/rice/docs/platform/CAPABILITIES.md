# Capacidades e permissões

O Permission Engine fica em `core/rice_core/capabilities/engine.py`.

## Capacidades

```text
system.read                 system.power.read          system.power.manage
network.read                network.connect            network.configure
network.destructive         media.read                 media.playback.control
media.destructive           desktop.read               desktop.window.manage
terminal.read               terminal.execute           security.audit
security.configure          clipboard.read             clipboard.manage
clipboard.destructive       screenshots.read           screenshots.manage
devices.read                devices.manage             devices.destructive
notifications.read          notifications.manage       context.read
context.manage              defaults.read              defaults.manage
services.read               services.manage            audio.read
audio.manage                deployment.read            deployment.manage
deployment.destructive      backup.manage              backup.destructive
events.read                 observability.read         jobs.read
jobs.manage                 workflows.read             workflows.execute
platform.manage             mock.manage
```

Cada operação registrada declara a capacidade exigida. `rice api capabilities` e os métodos `system.capabilities` e `capabilities.list` mostram as capacidades e a relação de cada operação com capacidade, classificação, confirmação, timeout e auditoria.

Métodos da plataforma também verificam capacidades, por exemplo `jobs.submit` exige `jobs.manage`, `workflows.execute` exige `workflows.execute` e `daemon.shutdown` exige `platform.manage`.

## Classificação

| Classificação | Quantidade de operações |
|---|---|
| read-only | 109 |
| state-changing | 57 |
| reversible | 11 |
| destructive | 8 |
| privileged | 2 |

As operações classificadas como `privileged` são `install` e `update`. Elas exigem `deployment.manage` e confirmação.

Operações destrutivas: `network.wifi.forget`, `clipboard.clear`, `deployment.uninstall`, `restore`, `config.restore`, `devices.bluetooth.remove`, `media.spotify.logout` e `network.wifi.disable`.

Operações que alteram estado são auditadas.

## Política

A política opcional fica em `$XDG_CONFIG_HOME/rice/platform.yaml`. `RICE_CAPABILITY_POLICY` permite indicar outro arquivo.

```yaml
capabilities:
  deny:
    - deployment.read
  allow:
    - media.read
    - network.read
allow_privileged: false
```

- `deny` remove capacidades.
- `allow`, quando presente, limita as capacidades à lista. `*` permite todas.
- `allow_privileged: false` recusa operações classificadas como privilegiadas.
- Um arquivo inválido retorna `NOT_CONFIGURED`.

Sem arquivo de política, as capacidades são concedidas ao usuário local.

O cliente pode enviar `params._meta.capabilities`. Essa lista só restringe as capacidades concedidas pela política. Ela não acrescenta capacidades negadas.

## Confirmação

Operações que exigem confirmação, chamadas por `operation.execute`, retornam `CONFIRMATION_REQUIRED` até receberem `confirmed: true` ou `options.yes: true`.

## Privilégios

O daemon executa com o usuário da sessão e recusa iniciar como root. Não há helper privilegiado nem integração com Polkit na plataforma. As operações usam as permissões que os módulos da v0.1 já utilizam.

## Limite de isolamento

As capacidades restringem as solicitações feitas pela API. Processos executados com o mesmo UID podem acessar o socket e os arquivos do usuário, e não ficam isolados entre si. Um processo do mesmo usuário também pode executar os comandos diretamente.

## Auditoria

A tabela `audit` registra operação, capacidade, classificação, cliente, resultado, código de saída, correlação, requisição, duração e detalhes com redação. `audit.list` consulta os registros.
