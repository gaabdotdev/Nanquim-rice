# Relatório de segurança — RICE Platform v0.2.0

Data: 20 de dezembro de 2026.

Os controles implementados estão descritos em [SECURITY.md](SECURITY.md). Este relatório registra o que foi verificado por execução.

## Testes de segurança da plataforma

Os 19 testes de `tests/security/test_platform_security.py` passaram.

| Teste | Verificação | Classificação |
|---|---|---|
| `test_socket_permissions` | Diretório do socket com 0700 e socket com 0600 | PASS |
| `test_daemon_runs_as_current_user` | O daemon executa com o UID atual, diferente de 0 | PASS |
| `test_no_tcp_listener` | Os sockets do processo do daemon não aparecem nas tabelas TCP | PASS |
| `test_database_and_log_permissions` | Banco com permissão 0600 | PASS |
| `test_oversized_message_rejected` | Mensagem acima de 1 MiB é recusada | PASS |
| `test_invalid_json` | JSON inválido retorna erro | PASS |
| `test_unknown_method` | Método desconhecido retorna `NOT_FOUND` | PASS |
| `test_arbitrary_shell_is_not_available` | Métodos genéricos de shell não estão disponíveis, e comandos do terminal que executam comandos escolhidos pelo chamador são recusados | PASS |
| `test_capability_enforcement` | Restrição de capacidade enviada pelo cliente é aplicada | PASS |
| `test_confirmation_required` | Operação que exige confirmação retorna `CONFIRMATION_REQUIRED` sem confirmação | PASS |
| `test_policy_denies_capability` | Política que nega uma capacidade impede a operação | PASS |
| `test_path_traversal` | Identificadores e nomes com caminho inválido são recusados | PASS |
| `test_command_injection_argument_is_literal` | Argumento com metacaracteres de shell é tratado como texto | PASS |
| `test_symlink_socket_path_is_refused` | Caminho de socket que é link simbólico é recusado | PASS |
| `test_errors_do_not_expose_stack_traces` | Erros enviados ao cliente não contêm stack trace | PASS |
| `test_rate_limit` | Excesso de requisições retorna `RATE_LIMITED` | PASS |
| `test_batch_limit` | Lote acima de 50 requisições é recusado | PASS |
| `test_mock_methods_absent_from_system_daemon` | Métodos simulados retornam `NOT_FOUND` no daemon do sistema | PASS |
| `test_audit_does_not_store_secrets` | A auditoria não armazena o segredo usado no teste | PASS |

Os 12 testes de `tests/security/test_security.py`, pertencentes à v0.1, também passaram. Entre eles estão a redação de credenciais, a ausência de arquivos de token no repositório e a recusa de destinos fora dos diretórios permitidos.

## Outros testes relacionados

| Verificação | Teste | Classificação |
|---|---|---|
| Lista de capacidades do cliente somente restringe | `test_client_capabilities_can_only_restrict` | PASS |
| Operações privilegiadas podem ser desativadas pela política | `test_privileged_operations_can_be_disabled` | PASS |
| Auditoria registra alteração de estado | `test_audit_records_state_change` | PASS |
| Lista permitida do terminal bloqueia execução de comandos | `test_terminal_allowlist_blocks_command_execution` | PASS |
| Injeção SQL tratada por parâmetros | `test_sql_injection_is_parameterized` | PASS |
| Banco em link simbólico recusado | `test_symlink_database_rejected` | PASS |
| Workflow recusa código arbitrário e operações desconhecidas | `test_rejects_arbitrary_code_and_unknown_operations` | PASS |
| Nome de workflow com travessia de caminho recusado | `test_path_traversal_name_rejected` | PASS |
| Job recusa tipo e argumentos desconhecidos | `test_unknown_type_and_arguments` | PASS |
| Evento malformado recusado | `test_malformed_event_rejected` | PASS |
| Evento duplicado descartado | `test_duplicate_id_and_content` | PASS |
| Redação dos logs da observabilidade | `test_log_redaction` | PASS |
| Modo simulado sem alteração do estado real verificado | `test_mock_mode_does_not_change_real_state` | PASS |
| Modo simulado indisponível sem fallback para operação real | `test_mock_unavailable_does_not_fall_back` | PASS |
| Cancelamento de job aguarda o término do handler | `test_cancellation_waits_for_handler` | PASS |
| Timeout e cancelamento encerram o processo do job | `test_process_timeout_and_cancellation_stop_process` | PASS |

O log do daemon isolado registra tentativas com argumentos contendo `;rm`, `;id`, `../../etc/passwd`, `; touch /tmp/x` e `; reboot`. As operações registradas terminaram com `INVALID_ARGUMENT` ou `NOT_AVAILABLE`.

## Permissões observadas

No ambiente isolado `/tmp/rice-v02-8SN8`:

| Caminho | Permissão |
|---|---|
| `/tmp/rice-v02-8SN8/run/rice` | 0700 |
| `/tmp/rice-v02-8SN8/run/rice/rice.sock` | 0600 |
| `rice.db`, `rice.db-wal`, `rice.db-shm` | 0600 |
| `daemon-stderr.log` | 0600 |

O processo do daemon executava com o usuário de UID 1000.

## Itens não verificados por execução

| Item | Classificação | Observação |
|---|---|---|
| Recusa de conexão de outro UID | NOT_TESTED | O servidor consulta `SO_PEERCRED` e fecha conexões de UID diferente. Nenhum teste usou outro usuário |
| Inicialização do daemon como root | NOT_TESTED | O código recusa UID 0. O teste executado confirmou o UID atual |
| Ativação e limites das unidades systemd | NOT_TESTED | `systemd-analyze verify` aceitou as unidades. Elas não foram instaladas nem iniciadas |
| Isolamento entre processos do mesmo UID | NOT_APPLICABLE | As permissões do socket e as capacidades não isolam processos com o mesmo UID. Esse limite está documentado em [SECURITY.md](SECURITY.md) |
| Polkit ou helper privilegiado | NOT_APPLICABLE | A plataforma não possui helper privilegiado nem integração com Polkit |

## Observações

- `UNAUTHORIZED` existe no contrato de erros. A recusa de conexão de outro UID fecha a conexão sem resposta JSON-RPC.
- `rice workflow execute` envia `confirmed: true`. As etapas do workflow usam essa confirmação ao chamar operações que exigem confirmação.
- O timeout declarado de cada operação não é aplicado como limite da execução síncrona.
- Durante o desenvolvimento, antes do executor simulado de jobs, `backup.create` no modo simulado criou backups no estado isolado do mock. O executor simulado atual não inicia os comandos reais.
- O teste `test_no_tcp_listener` emitiu `ResourceWarning` porque abriu `/proc/net/tcp` e `/proc/net/tcp6` sem fechar os arquivos. A verificação do teste passou.

Não foi identificado defeito de segurança classificado como CRITICAL ou HIGH nos testes executados. Os itens marcados como NOT_TESTED permanecem sem comprovação por execução.
