# Matriz de integração — RICE Platform v0.2.0

Data: 20 de dezembro de 2026.

Os resultados abaixo correspondem à execução final da suíte, com 267 testes, 266 aprovados e 1 ignorado.

## Fluxos principais

| Fluxo | Caminho exercitado | Teste | Ambiente | Classificação |
|---|---|---|---|---|
| A — CLI até o sistema | `rice network status --json` inicia o daemon, passa por `cli.invoke` e registra `network.status` nos logs do daemon. O teste verifica o socket e o contador `rpc_requests_total` | `test_flow_a_cli_network_status_through_api` | Ambiente isolado, daemon do sistema | PASS |
| B — evento de música | `media.next` no daemon simulado publica `media.track.changed`. O assinante recebe o evento e o snapshot de mídia mostra a faixa `N: Rei de Unova`, com `stale: false` | `test_flow_b_media_event_reaches_state_and_subscriber` | Modo simulado | PASS |
| C — operação assíncrona | `rice jobs submit network.benchmark` cria um job simulado. O job termina em `SUCCEEDED`. Os eventos `job.queued`, `job.started`, `job.progress` e `job.succeeded` são encontrados, e o evento do job aparece em `events.persisted`. Logs e listagem do job são consultados pelo CLI | `test_flow_c_async_benchmark_job` | Modo simulado | PASS |
| D — UI Sandbox | O exemplo TypeScript `mock-events.ts` recebe `media.track.changed` e lê o estado de mídia com `mode: mock`. O exemplo `status.ts` executa com `RICE_MOCK=1` | `test_flow_d_ui_sandbox_with_typescript_sdk` | Modo simulado e Node.js | PASS |
| E — recuperação | `install --dry-run --local`, `backup --label flow-e --yes --local`, alteração controlada de um arquivo, verificação do backup, `restore --yes --force --local` e nova verificação. O arquivo volta ao conteúdo original | `test_flow_e_deployment_backup_failure_and_rollback` | Ambiente isolado, execução local | PASS |

O fluxo B usa o provider simulado de mídia. Ele não demonstra a entrega de um evento produzido pelo Spotify ou pelo MPRIS real.

O fluxo C usa o executor simulado do benchmark. Ele não mede a rede real.

O fluxo E usa `--local`. Ele demonstra backup e restauração pelos comandos existentes, executados pela camada de aplicação no processo do CLI. Ele não envia essas operações pelo socket.

O teste de instalação do fluxo E aceita os códigos 0, 1 e 3 para `install --dry-run --local`.

## Integrações adicionais

| Integração | Teste | Classificação |
|---|---|---|
| Exemplos Python de status, eventos e jobs | `test_python_sdk_examples` | PASS |
| SDK Python: erro `NOT_FOUND`, desconexão e socket ausente com `NOT_AVAILABLE` | `test_sdk_disconnect_and_errors` | PASS |
| CLI de workflows: lista, execução e histórico | `test_workflows_cli` | PASS |
| Comandos do CLI da plataforma e parada do daemon | `test_platform_cli_commands` | PASS |
| Ações simuladas sem alteração do perfil de energia real e sem backup no diretório do ambiente isolado | `test_mock_mode_does_not_change_real_state` | PASS |
| Modo simulado indisponível sem execução real | `test_mock_unavailable_does_not_fall_back` | PASS |
| Emissão dos eventos simulados e seleção de cenários | `test_mock_scenarios_and_events` | PASS |
| Resultados locais iguais aos resultados pelo daemon | `test_local_and_daemon_results_match` | PASS |
| Trace da requisição com os spans da operação | `test_observability_trace_links_request` | PASS |
| Replay de eventos após reconexão do cliente | `test_event_replay_after_client_reconnect` | PASS |
| Métodos do daemon presentes no contrato | `test_daemon_methods_are_in_contract` | PASS |
| Respostas reais compatíveis com os schemas | `test_responses_match_schemas` | PASS |
| Contrato TypeScript correspondente às operações | `test_typescript_contract_matches_operations` | PASS |
| Clientes JSON que consomem contratos do core | `test_json_clients_consume_core_contracts` | PASS |

O teste `test_workflows_cli` aceita `SUCCEEDED` ou `FAILED` como estado final da execução de `system-audit`.

Em uma execução separada, em ambiente temporário, `system-audit` terminou com job `SUCCEEDED` e resultado `COMPLETED_WITH_ERRORS`, porque a etapa `doctor` terminou com código 1 e tinha `on_failure: continue`. `development-start` e `homelab-check` terminaram com resultado `SUCCEEDED`.

## Falhas

| Falha | Teste | Comportamento verificado | Classificação |
|---|---|---|---|
| Daemon indisponível | `test_daemon_unavailable_falls_back_to_local_execution` | Com `RICE_DAEMON_AUTOSTART=0`, `modules list` executa localmente e retorna código 0 | PASS |
| Socket desconectado | `test_disconnected_socket_is_reported_by_sdk` | Depois de SIGKILL no daemon, a chamada do SDK retorna `NOT_AVAILABLE`, recuperável | PASS |
| Reinício após encerramento abrupto | `test_restart_after_crash_removes_stale_socket` | O socket obsoleto permanece após SIGKILL; `daemon start` inicia novamente e `network status` retorna código 0 | PASS |
| Provider parado | `test_provider_failure_does_not_stop_other_modules` | Com `PATH` sem ferramentas externas, o provider de rede fica indisponível e os outros domínios respondem | PASS |
| Banco indisponível por corrupção | `test_corrupt_database_recovers_on_start`, `test_corrupt_database_is_quarantined` | O banco corrompido é colocado em quarentena e o daemon inicia com banco novo | PASS |
| Evento duplicado | `test_duplicate_id_and_content` | Duplicata por identificador e por conteúdo é descartada | PASS |
| Job interrompido | `test_interrupted_job_is_marked_failed_after_restart`, `test_recovery_marks_interrupted_jobs` | Job interrompido passa para `FAILED` com `INTERRUPTED` | PASS |
| Cliente desconectado | `test_client_disconnect_does_not_stop_daemon` | Cliente fecha a conexão durante uma mensagem incompleta; o daemon continua respondendo a `rpc.ping` | PASS |
| Schema incompatível | `test_incompatible_version_is_reported`, `test_newer_schema_is_refused` | Versão incompatível da API retorna `INCOMPATIBLE_VERSION`; banco com schema mais novo é recusado | PASS |
| Payload inválido | `test_invalid_payloads`, `test_invalid_json` | JSON inválido retorna -32700; versão JSON-RPC inválida e lote vazio retornam -32600; argumento desconhecido retorna `INVALID_ARGUMENT`; a conexão continua respondendo | PASS |
| Daemon duplicado | `test_duplicate_daemon_refused` | Segundo daemon no mesmo socket é recusado | PASS |
| Encerramento limpo | `test_graceful_shutdown_removes_socket` | O encerramento remove o socket | PASS |
| Jobs persistidos após reinício | `test_restart_keeps_persisted_jobs` | Jobs concluídos continuam consultáveis | PASS |

## Integrações com o sistema

| Integração | Classificação | Observação |
|---|---|---|
| NetworkManager, consulta somente leitura | PASS | `test_networkmanager_status` |
| MPRIS, consulta somente leitura | PASS | `test_mpris_players` |
| systemd, consulta somente leitura | PASS | `test_systemd_services` |
| D-Bus e portais | PASS | `test_dbus_and_portals` |
| IPC do Hyprland | NOT_AVAILABLE | `test_hyprland_ipc` ignorado com `IPC do Hyprland indisponível` no ambiente de teste |
| Eventos reais dos adaptadores da v0.1 entregues pela ponte ao Event Engine | NOT_TESTED | O fluxo B usou eventos simulados. A ponte lê o arquivo e o socket de eventos da v0.1 |
| Ativação por socket do systemd | NOT_TESTED | Unidades verificadas por `systemd-analyze verify`, sem instalação |
| Interface gráfica | NOT_APPLICABLE | Fora do escopo desta versão |
