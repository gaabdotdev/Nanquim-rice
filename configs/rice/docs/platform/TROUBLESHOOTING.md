# Solução de problemas

## O daemon não inicia

```bash
rice daemon status --json
rice daemon logs
```

O erro padrão do processo iniciado pelo CLI fica em `$XDG_STATE_HOME/rice/platform/daemon-stderr.log`.

Causas tratadas pelo daemon:

- execução como root: recusada;
- outro daemon ativo no mesmo socket: `Já existe um daemon ativo`;
- caminho do socket ou diretório como link simbólico: recusado;
- arquivo no caminho do socket que não é socket: não é removido.

Um socket deixado por encerramento abrupto é removido na próxima inicialização quando nenhum processo responde nele.

## Executar sem o daemon

```bash
RICE_BACKEND=local rice network status
rice network status --local
```

## Modo simulado indisponível

A mensagem `o modo simulado não está disponível; nenhuma operação real foi executada.` indica que o daemon simulado não respondeu e a inicialização automática falhou ou estava desativada.

```bash
rice dev mock start
rice dev mock status
```

## Operação exige confirmação

`CONFIRMATION_REQUIRED` indica que a operação precisa de `confirmed: true` na API, ou de `--yes` no CLI.

## Comando do terminal recusado pela API

`FORBIDDEN` com a mensagem sobre comandos arbitrários do terminal indica argumento fora da lista permitida. Execute esse comando pelo CLI local.

## Eventos ausentes

Os eventos do sistema chegam ao daemon pela ponte com o arquivo e o socket de eventos da v0.1. Se o observador `rice-events.service` estiver parado, eventos de Hyprland, D-Bus e udev não são produzidos por ele.

```bash
rice events status
rice api call events.status
```

## Banco corrompido

Na abertura, um banco corrompido é movido para `rice.db.corrupt-<data>` e substituído por um banco novo. `rice api call persistence.status` mostra `recovery`.

## Provider indisponível

```bash
rice api call providers.health
rice observability health
```

Um provider indisponível aparece como `NOT_AVAILABLE`. Os demais domínios continuam disponíveis.

## Unidades systemd

As unidades usam `%h/Documentos/gitHub/RICE/rice-daemon`. Se o repositório estiver em outro diretório, ajuste `ExecStart` antes de instalar as unidades.
