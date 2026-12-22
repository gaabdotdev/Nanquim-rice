# Arquitetura

O RICE é dividido em três camadas.

1. **Core**: CLI, descoberta de módulos, deployment, backup, diagnóstico, eventos, IPC, estado, logs e controles de segurança.
2. **Modules**: funcionalidades independentes, cada uma com `module.yaml` e ponto de entrada.
3. **Experience**: interfaces visuais futuras. Esta camada não foi implementada.

## Estrutura

```text
RICE/
├── rice                         executável da CLI
├── core/rice_core/
│   ├── cli/                     analisador e comandos centrais
│   ├── modules/registry.py      descoberta por modules/*/module.yaml
│   ├── deployment/engine.py     plano, instalação, verificação e restauração
│   ├── backup/manager.py        backups de arquivos e links
│   ├── diagnostics/doctor.py    diagnóstico unificado
│   ├── events/                  contrato, barramento e adaptadores
│   ├── ipc/hyprland.py          socket de comando do Hyprland
│   ├── state/store.py           JSON e JSONL
│   ├── logging/logger.py        log em JSONL
│   ├── security/                redação de credenciais e validação de caminhos
│   ├── runtime/context.py       opções globais da execução
│   └── paths.py                 caminhos XDG
├── modules/                     14 módulos
├── systemd/user/                unidades de usuário
├── shared/libraries/rice_module.py
├── tests/
└── docs/
```

Os diretórios `config/`, `core/backup`, `core/cli`, `core/deployment`, `core/diagnostics`, `core/events`, `core/ipc`, `core/logging`, `core/security`, `core/state`, `core/schemas`, `shared/contracts`, `shared/schemas`, `scripts/` e `tests/fixtures`, `tests/mocks` ficaram sem arquivos. O código do Core está em `core/rice_core/`, e as configurações ficam nos módulos responsáveis. Nenhum arquivo vazio foi criado para preencher esses diretórios.

## Descoberta de módulos

O Core lê `modules/*/module.yaml`. Cada manifesto declara nome, versão, descrição, ponto de entrada, nomes na CLI, dependências, pacotes, arquivos de deployment, serviços, permissões, recursos opcionais, testes e estado de instalação.

O ponto de entrada implementa `register(sub)` para registrar seus comandos e `handle(args, ctx)` para executá-los. Quando implementa `checks(ctx)`, o `rice doctor` inclui o diagnóstico do módulo.

Aliases: `health` para `system-health`, `context` para `context-manager`, `defaults` para `application-defaults` e `services` para `system-services`.

## Módulos

| Módulo | Comando | Responsabilidade |
|---|---|---|
| terminal | `rice terminal` | encaminha ao `rice-terminal` existente |
| hyprland | `rice hyprland`, `rice workspace` | configuração modular e áreas de trabalho |
| system-services | `rice services`, `rice audio` | D-Bus, Polkit, áudio, portais, bloqueio e inatividade |
| network | `rice network` | NetworkManager, diagnósticos e benchmarks |
| media | `rice media` | MPRIS, capas, letras e Spotify opcional |
| system-health | `rice health` | CPU, GPU, memória, armazenamento, bateria e sensores |
| power | `rice power` | power-profiles-daemon |
| security | `rice security` | auditoria somente leitura |
| clipboard | `rice clipboard` | wl-clipboard e cliphist |
| screenshots | `rice screenshots` | grim, slurp e wf-recorder |
| devices | `rice devices` | Bluetooth, USB e áudio |
| notifications | `rice notifications` | mako e modo não perturbe |
| context-manager | `rice context` | perfis operacionais |
| application-defaults | `rice defaults` | associações XDG |

## Configuração e estado

As configurações-fonte ficam no repositório. O deployment cria links simbólicos nos destinos do usuário e registra origem, destino, método, checksums e backup em `$XDG_STATE_HOME/rice/deployment/manifest.json`.

Dados de execução:

| Dado | Local |
|---|---|
| Logs | `$XDG_STATE_HOME/rice/logs/rice.log` |
| Eventos | `$XDG_STATE_HOME/rice/events/events.jsonl` |
| Manifesto de deployment | `$XDG_STATE_HOME/rice/deployment/manifest.json` |
| Backups | `$XDG_STATE_HOME/rice/backups/` |
| Histórico de rede | `$XDG_STATE_HOME/rice/network/` |
| Relatórios de saúde | `$XDG_STATE_HOME/rice/health/` |
| Estado do contexto | `$XDG_STATE_HOME/rice/` |
| Cache de capas e letras | `$XDG_CACHE_HOME/rice/media/` |
| Socket de eventos | `$XDG_RUNTIME_DIR/rice/events.sock` |
| Estado da gravação | `$XDG_RUNTIME_DIR/rice/recording.json` |

O diretório padrão de estado é `~/.local/state/rice`, com permissão 0700.

## Eventos

O observador `rice events watch` executa adaptadores independentes:

- socket de eventos do Hyprland, com reconexão;
- D-Bus: MPRIS, NetworkManager, UPower, power-profiles-daemon, unidades do systemd, chamadas de notificação e bloqueio de sessão;
- udev, para conexão e desconexão de dispositivos.

Os eventos são gravados em JSONL e distribuídos por um socket Unix com permissão 0600. Eventos repetidos dentro de 0,25 segundo são suprimidos. Não há API TCP. A unidade `systemd/user/rice-events.service` pode manter o observador ativo, mas não é habilitada automaticamente.

O contrato dos nomes está em `core/rice_core/events/schema.py`.

## Códigos de saída

| Código | Significado |
|---|---|
| 0 | sucesso |
| 1 | erro |
| 2 | uso inválido |
| 3 | recurso indisponível |
| 4 | confirmação necessária |
| 5 | conflito |
