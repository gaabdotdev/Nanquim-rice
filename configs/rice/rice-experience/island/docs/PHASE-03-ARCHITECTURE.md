# RICE Island — Fase 03: arquitetura e contratos

Versão da ilha: 0.3.0.

## Fluxo

```
Serviços do sistema e RICE Core
        │
        ▼
Adaptador da plataforma (integrations/platform/bridge.py)
  ├─ providers: connectivity_provider, system_provider, activity_provider
  ├─ ações permitidas: system_actions
  ├─ leitura e sinais: system_state
  └─ mídia, áudio e notificações da Fase 02
        │  mensagens JSON por linha
        ▼
PlatformBridge.qml
  ├─ PresentationModel.qml   mídia, capa, letras, áudio, privacidade
  ├─ SystemModel.qml         conectividade, áudio, brilho, energia, atividade, ações
  └─ IslandEventController.qml + EventCoordinator.js + EventPolicy.js
        │
        ▼
IslandWindow.qml
  ├─ NavigationModel.js      escolha da tab pela origem da expansão
  ├─ estado da Island        StateController
  └─ indicação de eventos pendentes
        │
        ▼
IslandSurface.qml → ExpandedContent.qml → TabBar + tabs
```

A interface não executa comandos do sistema. Ela envia ao adaptador o nome de uma ação da lista permitida e parâmetros validados.

## Navegação

`core/navigation/NavigationModel.js` define as cinco tabs:

| Identificador | Rótulo |
|---|---|
| `inicio` | Início |
| `conectividade` | Conectividade |
| `midia` | Mídia |
| `sistema` | Sistema |
| `atividade` | Atividade |

`tabForExpansion` escolhe a tab quando o painel abre:

1. contexto solicitado por comando (`mediaShow expanded` solicita Mídia);
2. expansão iniciada em `IDLE` abre Início;
3. evento compacto ativo: mídia abre Mídia, volume abre Sistema, notificação abre Atividade, rede e Bluetooth abrem Conectividade, bateria e energia abrem Sistema;
4. sem contexto, Início.

`onEventWhileExpanded` sempre conserva a tab ativa. Quando o evento pertence a outra tab, ele é contado como pendente nessa tab.

`legacyContext` mantém os valores da Fase 02 em `expandedContext`: `media` para a tab Mídia e `overview` para as demais.

Atalhos no estado expandido:

| Tecla | Ação |
|---|---|
| Clique na tab | seleciona a tab |
| Setas esquerda e direita, Home e End, com foco na barra de tabs | muda a tab |
| Ctrl+Tab e Ctrl+Shift+Tab | próxima tab e tab anterior |
| Alt+1 a Alt+5 | seleciona a tab correspondente |
| Tab | percorre os controles |
| Enter ou Espaço | aciona o controle com foco |
| Setas nos controles deslizantes | altera o valor em passos de 5 |
| Escape | recolhe o painel |

## Eventos

O coordenador da Fase 02 continua sendo o único mecanismo de eventos da ilha. Cada evento normalizado inclui:

`id`, `origin`, `type`, `kind`, `priority`, `priorityRank`, `priorityClass`, `timestamp`, `title`, `content`, `context`, `dedupeKey`, `similarityKey`, `expiresAt`, `actions`, `capabilities`, `groupCount`, `payload`, `groupKey`, `correlationId` e `state`.

Classes:

| Classe | Origem na política |
|---|---|
| P0 — Crítica | prioridade crítica: bateria crítica, alerta de segurança, falha crítica; bateria fraca com até 5% |
| P1 — Alta | prioridade de notificação importante ou superior: falhas de operação e de jobs, perda de conexão, bateria fraca, notificação urgente |
| P2 — Normal | notificações comuns, mídia, volume e mute, eventos informativos apresentados |
| P3 — Baixa | progresso de jobs, downloads e benchmarks, posição de reprodução, sinal de rede, alterações de bateria, serviços observados |

Um provider pode informar `priorityClass`, mas a classe pedida só pode reduzir a prioridade definida pela política.

Fila e organização:

- fila ordenada pela prioridade da Fase 02 e, em empate, pela ordem de chegada;
- limite de 16 eventos na fila; o descarte remove o evento de menor prioridade e registra o estado `discarded` no histórico e na atividade;
- deduplicação pela chave `dedupeKey`;
- coalescência de eventos do mesmo grupo, incluindo volume, mídia e progresso de uma mesma tarefa;
- agrupamento de notificações com mesma origem e mesmo título no registro da atividade;
- eventos que aguardam mais de 8 s recebem prioridade adicional na escolha do próximo evento;
- registro de atividade limitado a 60 entradas;
- expiração conforme a duração do evento; enquanto o painel está aberto ou há interação, a validade dos eventos é estendida.

A ordem de apresentação da cápsula da Fase 02 foi preservada, inclusive a precedência do volume sobre notificações exigida pelos testes daquela fase.

## Mensagens do adaptador

Mensagens novas enviadas pelo adaptador:

```
{"kind": "system-state", "section": "connectivity|audio|brightness|power|activity", "state": {...}, "updatedAt": 0}
{"kind": "command-result", "request": "...", "command": "<ação>", "action": "<ação>", "ok": true, "message": "..."}
```

Comandos aceitos pelo adaptador:

```
{"command": "system-refresh", "sections": ["connectivity"]}
{"command": "system-view", "expanded": true}
{"command": "system-privacy", "private": true}
{"command": "system-action", "action": "audio.volume", "params": {"value": 40}, "confirmed": false}
```

Cada consulta ao Core devolve `available`, `ok`, `data`, `message` e `updatedAt`. Quando o Core não responde, `available` é falso e a interface mostra indisponibilidade.

## Ações permitidas

| Ação da interface | Operação | Confirmação |
|---|---|---|
| `audio.volume` | `audio.volume` | não |
| `audio.mute` | `audio.mute` | não |
| `audio.microphone-mute` | `audio.mute` com `source: true` | não |
| `audio.output`, `audio.input` | `audio.set-default` | não |
| `wifi.enable` | `network.wifi.enable` | não |
| `wifi.disable` | `network.wifi.disable` | sim |
| `wifi.connect` | `network.wifi.connect`, somente perfil salvo | não |
| `wifi.disconnect` | `network.wifi.disconnect` | sim |
| `bluetooth.connect` | `devices.bluetooth.connect` | não |
| `bluetooth.disconnect` | `devices.bluetooth.disconnect` | não |
| `power.profile` | `power.set` | sim |
| `brightness.set` | `ddcutil setvcp 10 <0–100>` | não |

Ações fora da lista, valores fora do intervalo, endereços Bluetooth inválidos e redes protegidas sem perfil salvo são recusados. O modo de simulação não envia ações ao sistema. A ilha não solicita nem armazena senhas de Wi-Fi.

## Atualização dos dados

- O adaptador lê as seções ao iniciar e quando o painel expandido abre.
- Sinais do NetworkManager, do UPower, dos perfis de energia e do BlueZ solicitam nova leitura da seção correspondente, com espera de 400 ms para agrupar sinais próximos.
- A assinatura `pactl subscribe` informa mudanças de saída e de entrada de áudio.
- Enquanto o painel está expandido, a seção de atividade é atualizada a cada 15 s para acompanhar jobs. Em `IDLE` não há leitura periódica.
- O processo `pactl subscribe` recebe `SIGTERM` quando o adaptador termina.

## IPC

| Função | Uso |
|---|---|
| `tab [id]` | consulta ou seleciona a tab no estado expandido |
| `systemStatus` | estado dos providers, navegação e eventos |
| `systemRefresh` | solicita nova leitura dos providers |
| `systemAction <json>` | envia uma ação da lista permitida |

`status` inclui `navigation` e `system`.

## Interface

`components/expanded/ExpandedContent.qml` contém o cabeçalho com o contexto, a barra de tabs, o conteúdo da tab ativa e a linha de feedback das ações. A tab Mídia reutiliza `MediaPanel` da Fase 02 e acrescenta a seleção de player quando há mais de um. A capa continua desenhada pela camada compartilhada de `IslandSurface.qml`, posicionada abaixo do cabeçalho e das tabs e acompanhando a rolagem da tab Mídia.

A mudança de altura causada pela troca de tab é animada pela mesma transição de geometria da superfície. Com movimento reduzido, a altura muda imediatamente.
