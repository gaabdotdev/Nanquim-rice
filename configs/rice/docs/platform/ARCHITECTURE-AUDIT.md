# Auditoria de arquitetura — RICE v0.1 antes da plataforma v0.2

Data: 20 de dezembro de 2026.

Escopo: estado do repositório `~/Documentos/gitHub/RICE` antes da implementação da plataforma v0.2. A classificação usa somente arquivos, comandos e testes observados.

## Estado do Git

- Branch `main`, HEAD `578cf2a`.
- Alterações não commitadas preservadas:
  - `modules/media/python/commands.py`
  - `modules/media/python/lyrics.py`
  - `tests/unit/test_media.py`
- Essas alterações corrigem a passagem de `ctx` para `lyrics_command` e a correspondência de letras pelo álbum.
- `python3 -m unittest discover -s tests -t .` executou 128 testes, todos aprovados, em 44,589 s.
- Versão declarada em `core/rice_core/__init__.py`: `0.1.0`.

## Inventário

| Componente | Local | Classificação | Observação |
|---|---|---|---|
| Core | `core/rice_core/` | IMPLEMENTED | CLI, deployment, backup, diagnóstico, eventos, IPC, estado JSON, logs e segurança |
| CLI | `rice`, `core/rice_core/cli/` | IMPLEMENTED | Encaminha comandos aos handlers do Core e dos módulos |
| Domain Modules | `modules/*/module.yaml` | IMPLEMENTED | 14 módulos descobertos por manifesto |
| Biblioteca dos módulos | `shared/libraries/rice_module.py` | IMPLEMENTED | Result, confirmação e execução de processos |
| Adapters de eventos | `core/rice_core/events/adapters/` | IMPLEMENTED | Hyprland, D-Bus (MPRIS, NetworkManager, UPower, energia, systemd, notificações, sessão) e udev |
| Event System | `core/rice_core/events/` | PARTIAL | Publicação, JSONL, socket Unix `events.sock` e supressão de duplicatas em 0,25 s. Não há sequence ID, assinatura por JSON-RPC, cursor de reconexão nem detecção de eventos perdidos |
| State | `core/rice_core/state/store.py` | PARTIAL | Leitura e escrita atômica de JSON e JSONL. Não há snapshot agregado com idade, fonte e indicador de dados desatualizados |
| IPC | `core/rice_core/ipc/hyprland.py` | IMPLEMENTED | Socket de comando do Hyprland |
| Configurações | `modules/*/config/`, `config/` | IMPLEMENTED | Configurações nos módulos. `config/` não contém arquivos |
| Persistência | arquivos JSON/JSONL em `$XDG_STATE_HOME/rice` | PARTIAL | Sem SQLite, migrations ou versionamento de schema |
| Jobs | — | NOT_IMPLEMENTED | Operações demoradas executam em primeiro plano |
| Services | `systemd/user/rice-events.service`, `systemd/user/rice-hypridle.service` | IMPLEMENTED | Unidades de usuário presentes no repositório; `systemctl --user list-units 'rice*'` não listou unidade carregada |
| IPC local de aplicação | — | NOT_IMPLEMENTED | O socket existente distribui somente eventos |
| Application Backend | — | NOT_IMPLEMENTED | Os handlers são chamados diretamente pelo CLI |
| Daemon de aplicação | — | NOT_IMPLEMENTED | Não existe `rice-daemon` |
| API JSON-RPC | — | NOT_IMPLEMENTED | — |
| Capabilities | manifestos com campo `permissions` descritivo | PARTIAL | Texto descritivo, sem autorização por operação |
| Providers | módulos chamam ferramentas externas diretamente | PARTIAL | Integrações existem dentro dos módulos, sem interface comum de provider nem provider simulado |
| Observability | `core/rice_core/logging/logger.py` | PARTIAL | Log JSONL com redação. Sem métricas, correlation ID nem tracing |
| Workflows | `modules/context-manager/config/*.yaml` | PARTIAL | Sete perfis operacionais. Não há definição declarativa de etapas com dependências |
| UI Sandbox | `tests/mocks/` | NOT_IMPLEMENTED | O diretório existe sem arquivos |
| SDK | `tests/integration/clients/rice_client.py` | PARTIAL | Cliente de teste que executa o CLI com `--json`. Não é SDK da API |
| Contratos | `shared/contracts/`, `shared/schemas/`, `core/schemas/` | NOT_IMPLEMENTED | Diretórios sem arquivos. O contrato de eventos está em `core/rice_core/events/schema.py` |
| Scripts | `scripts/` | NOT_CONFIGURED | Diretório sem arquivos no inventário |
| Testes | `tests/unit`, `tests/integration`, `tests/security` | IMPLEMENTED | 128 testes aprovados |
| Documentação v0.1 | `docs/`, `IMPLEMENTATION-REPORT.md` | IMPLEMENTED | Arquitetura, segurança, automação e auditorias |

## Módulos

| Módulo | Comandos da CLI | Estado |
|---|---|---|
| terminal | `rice terminal` | IMPLEMENTED |
| hyprland | `rice hyprland`, `rice workspace` | IMPLEMENTED |
| system-services | `rice services`, `rice audio` | IMPLEMENTED |
| network | `rice network` | IMPLEMENTED |
| media | `rice media` | IMPLEMENTED |
| system-health | `rice health`, `rice system-health` | IMPLEMENTED |
| power | `rice power` | IMPLEMENTED |
| security | `rice security` | IMPLEMENTED |
| clipboard | `rice clipboard` | IMPLEMENTED |
| screenshots | `rice screenshots` | IMPLEMENTED |
| devices | `rice devices` | IMPLEMENTED |
| notifications | `rice notifications` | IMPLEMENTED |
| context-manager | `rice context` | IMPLEMENTED |
| application-defaults | `rice defaults` | IMPLEMENTED |

## Contratos existentes

Saída JSON do CLI:

```json
{
  "ok": true,
  "command": "network status",
  "exit_code": 0,
  "message": "...",
  "data": {}
}
```

Códigos de saída: 0 sucesso, 1 erro, 2 uso inválido, 3 indisponível, 4 confirmação necessária, 5 conflito.

Evento v0.1:

```json
{
  "id": "...",
  "name": "media.track.changed",
  "source": "mpris",
  "timestamp": "...",
  "payload": {}
}
```

O nome precisa corresponder a `^[a-z][a-z0-9]*(\.[a-z][a-z0-9_]*)+$`.

Opções globais aceitas em qualquer posição: `--json`, `--yes`/`-y`, `--dry-run`, `--verbose`/`-v` e `--timeout`.

Distribuição de eventos v0.1:

- arquivo `$XDG_STATE_HOME/rice/events/events.jsonl`, limitado a 5000 linhas;
- socket `$XDG_RUNTIME_DIR/rice/events.sock`, permissão 0600, uma linha JSON por evento.

## Problemas arquiteturais

1. A CLI chama os handlers diretamente. Não existe camada de aplicação compartilhada por outros clientes.
2. Não há processo de aplicação nem API local para consultar operações com contratos versionados.
3. O estado é composto por arquivos específicos. Clientes precisam executar comandos para obter o estado atual.
4. Os eventos não possuem número de sequência, o que impede detectar perdas após reconexão.
5. Operações demoradas, como benchmark e backup, bloqueiam o processo que as iniciou.
6. As permissões dos manifestos são descritivas e não são verificadas por operação.
7. Não há modo simulado isolado para desenvolver interfaces.
8. Não há SDK que consuma uma API comum.

## Componentes reaproveitáveis

- Descoberta de módulos por `module.yaml`.
- Analisador de argumentos e handlers existentes, que contêm as regras de cada módulo.
- Modelo `Result` e renderização textual e JSON.
- Barramento de eventos, validação de nomes e adaptadores Hyprland, D-Bus e udev.
- Redação de credenciais.
- Validação de caminhos do deployment.
- Backup e restauração.
- Diagnóstico `rice doctor`.
- Caminhos XDG privados.
- Cliente de teste `tests/integration/clients/rice_client.py` como referência do envelope JSON.

## Dependências

- Python 3.13.5 e PyYAML 6.0.2.
- SQLite 3.46.1 pela biblioteca padrão `sqlite3`.
- Node.js 22.15.0, capaz de executar TypeScript com `--experimental-strip-types`.
- NetworkManager, MPRIS, Hyprland IPC, D-Bus, systemd e udev, conforme cada módulo.
- O pacote Python `coverage` não está instalado.

## Riscos

| Risco | Mitigação prevista |
|---|---|
| Alterar a saída ou os códigos de saída da v0.1 | Executar os mesmos handlers pelo backend e comparar a saída |
| Perder o terminal interativo ou a entrada padrão ao encaminhar comandos ao daemon | Manter execução local, pela mesma camada de aplicação, para comandos interativos, com entrada padrão ou acompanhamento contínuo |
| Daemon indisponível impedir comandos existentes | Usar a camada de aplicação no próprio processo quando o daemon não puder atender |
| Comandos com confirmação perderem a pergunta interativa | Executar localmente as operações que pedem confirmação quando a entrada é um terminal |
| Conflito com o socket do observador de eventos | O daemon lê os eventos publicados pelo observador existente e só inicia adaptadores quando o observador não está ativo |
| Mock alterar o sistema real | Socket, banco, estado e providers separados; operações simuladas não chamam os módulos reais |
| Alterações de letras ainda não commitadas | Não modificar essas correções |
| Inicialização do CLI aumentar | Medir a latência antes e depois |

## Plano de migração

1. Registrar a auditoria e os contratos.
2. Criar a camada de aplicação que executa os handlers existentes.
3. Expor essa camada por JSON-RPC em socket Unix, dentro do `rice-daemon`.
4. Adicionar estado, eventos com sequência, jobs, capacidades, persistência, observabilidade e workflows.
5. Integrar providers que reutilizam os módulos.
6. Criar o modo simulado e os SDKs.
7. Fazer o CLI usar a camada de aplicação e a API local.
8. Executar os testes da v0.1 e os novos testes.
9. Remover uma implementação duplicada somente se a equivalência for demonstrada. A migração prevista reutiliza os handlers, sem substituí-los.

Rollback: a variável `RICE_BACKEND=local` mantém a execução da camada de aplicação no processo do CLI, sem usar o socket. Os handlers da v0.1 permanecem nos módulos.

## Compatibilidade com a v0.1

- Os comandos existentes continuam registrados pelos mesmos módulos.
- O envelope JSON e os códigos de saída permanecem.
- Os campos antigos dos eventos permanecem. Campos novos podem ser acrescentados.
- O socket `events.sock` continua disponível para clientes da v0.1.
- As alterações não commitadas do módulo de mídia são preservadas.
- Nenhuma unidade systemd é habilitada automaticamente.
