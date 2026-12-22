# Segurança da plataforma

## Processo e transporte

- O `rice-daemon` recusa iniciar com UID 0.
- A API escuta somente em socket Unix. Não há listener TCP.
- O diretório do socket usa 0700 e o socket usa 0600.
- Conexões de outro UID são recusadas pela verificação de `SO_PEERCRED`.
- Um caminho de socket ou diretório que seja link simbólico é recusado. Um arquivo existente que não seja socket não é removido.
- O log de erro padrão do daemon e os arquivos do SQLite usam permissão 0600.

## Entrada

- Mensagens maiores que 1 MiB são recusadas.
- JSON inválido e requisições fora do formato JSON-RPC 2.0 retornam erro.
- Lotes aceitam até 50 requisições.
- Cada conexão aceita 100 requisições por segundo, com rajada de 200.
- Há limite de 32 conexões.
- Métodos desconhecidos retornam `NOT_FOUND`. Não existe método genérico de execução de shell.
- Argumentos de operações são validados contra o schema derivado do analisador.
- Jobs aceitam somente tipos registrados e parâmetros declarados.
- Workflows aceitam somente operações registradas e recusam campos de execução de código.
- Nomes de workflow e identificadores de job são validados, o que impede caminhos com `..`.
- Comandos do terminal que podem executar comandos escolhidos pelo chamador são recusados pela API.

## Permissões

As operações declaram capacidade, classificação e confirmação. A política opcional pode negar capacidades e operações privilegiadas. Detalhes em [CAPABILITIES.md](CAPABILITIES.md).

As capacidades organizam o acesso pela API. Elas não isolam processos que executam com o mesmo UID. Esses processos podem acessar o socket, os arquivos do usuário e executar os comandos diretamente.

Não há helper privilegiado nem integração da plataforma com Polkit. O daemon não chama `sudo`.

## Dados

- Logs, auditoria e payloads de eventos passam pela redação de credenciais.
- Erros enviados aos clientes não contêm stack traces.
- O banco recusa caminho que seja link simbólico.
- O destino de backup do banco não pode ser link simbólico.
- O modo simulado usa socket, banco, diretórios e ambiente separados.

## Testes

Os testes de segurança da plataforma estão em `tests/security/test_platform_security.py`. Os resultados estão em [SECURITY-REPORT.md](SECURITY-REPORT.md).
