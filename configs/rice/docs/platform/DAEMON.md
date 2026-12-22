# RICE Daemon

O executável `rice-daemon` mantém o backend em execução e atende a API local.

## Ciclo de vida

```bash
rice daemon status
rice daemon start
rice daemon stop
rice daemon restart
rice daemon logs
```

A opção `--mock` aplica esses comandos ao daemon simulado.

O CLI inicia o daemon sob demanda quando um comando pode usar a API. O processo iniciado pelo CLI recebe `--idle-timeout 900`, salvo quando `RICE_DAEMON_IDLE_TIMEOUT` define outro valor. Sem conexões abertas e sem jobs ativos, o daemon encerra depois desse período. O valor pode ser alterado pela variável.

`RICE_DAEMON_AUTOSTART=0` desativa a inicialização automática. Nesse caso, comandos da v0.1 executam a camada de aplicação no processo do CLI. No modo simulado, a indisponibilidade do daemon retorna código 3 e não executa a operação real.

O daemon recusa execução como root. Um segundo daemon no mesmo socket é recusado com a mensagem `Já existe um daemon ativo`.

O encerramento por `daemon.shutdown`, SIGTERM ou SIGINT fecha conexões, encerra jobs, aplica a retenção do banco e remove o socket criado pelo próprio processo. Se o arquivo nesse caminho tiver sido substituído por outro socket, o encerramento preserva o socket substituto. Se o arquivo do socket desaparecer ou for substituído, o daemon encerra. Um socket obsoleto deixado por encerramento abrupto é removido na inicialização seguinte, desde que nenhum processo responda nele.

## Sockets

| Modo | Socket |
|---|---|
| Sistema | `$XDG_RUNTIME_DIR/rice/rice.sock` |
| Simulado | `$XDG_RUNTIME_DIR/rice/mock/rice.sock` |

O diretório usa permissão 0700 e o socket usa 0600. O arquivo de PID fica ao lado do socket, com extensão `.pid`.

O log de erro padrão do processo iniciado pelo CLI fica em `$XDG_STATE_HOME/rice/platform/daemon-stderr.log`, ou em `$XDG_STATE_HOME/rice/mock/daemon-stderr.log` no modo simulado, com permissão 0600.

`rice daemon logs` mostra o log JSONL do RICE, `$XDG_STATE_HOME/rice/logs/rice.log`.

## systemd de usuário

Os arquivos ficam no repositório:

- `systemd/user/rice-daemon.service`
- `systemd/user/rice-daemon.socket`
- `systemd/user/rice-daemon-mock.service`
- `systemd/user/rice-daemon-mock.socket`

As unidades de socket escutam `%t/rice/rice.sock` e `%t/rice/mock/rice.sock`, com `SocketMode=0600` e `DirectoryMode=0700`. Os serviços exigem a unidade de socket correspondente, reiniciam em caso de falha após 3 segundos e definem `MemoryMax=512M`, `TasksMax=128`, `UMask=0077` e `NoNewPrivileges=yes`.

`ExecStart` aponta para `%h/Documentos/gitHub/RICE/rice-daemon`. Esse caminho corresponde ao diretório do repositório nesta instalação.

O daemon aceita o descritor herdado do systemd quando `LISTEN_PID` corresponde ao processo e `LISTEN_FDS` é pelo menos 1. Nesse caso, o encerramento não remove o socket pertencente ao systemd.

As unidades não foram instaladas nem habilitadas. Para usá-las, copie ou vincule os arquivos em `~/.config/systemd/user/` e inicie a unidade de socket:

```bash
mkdir -p ~/.config/systemd/user
ln -s ~/Documentos/gitHub/RICE/systemd/user/rice-daemon.service ~/.config/systemd/user/
ln -s ~/Documentos/gitHub/RICE/systemd/user/rice-daemon.socket ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user start rice-daemon.socket
```

Quando `rice-daemon.socket` está instalado em `~/.config/systemd/user/`, `rice daemon start` tenta iniciar essa unidade. Sem ela, inicia o processo diretamente.

`systemd-analyze verify` aceitou as quatro unidades com `HOME=/home/gaab`. A ativação por socket do systemd não foi executada em teste automatizado.

O serviço iniciado pelo systemd não recebe limite de inatividade e permanece ativo até ser encerrado.

## Isolamento de falhas

A indisponibilidade de um provider é registrada no estado dos providers. Os demais domínios continuam respondendo. O teste `test_provider_failure_does_not_stop_other_modules` iniciou o daemon com um `PATH` sem as ferramentas externas: o provider de rede ficou indisponível, o provider do sistema permaneceu disponível e `modules` respondeu com código 0.
