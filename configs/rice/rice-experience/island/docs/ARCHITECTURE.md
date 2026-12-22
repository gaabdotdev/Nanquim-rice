# Arquitetura — RICE Island, Etapa 01

## Tecnologia

A ilha usa Quickshell 0.3.0, Qt 6.8.2, QtQuick/QML e Wayland Layer Shell. A sessão observada usa Hyprland 0.55.2. A auditoria que fundamenta essa escolha está em [ENVIRONMENT-AUDIT.md](ENVIRONMENT-AUDIT.md).

A entrada carregada pelo Quickshell é `rice-experience/island/shell.qml`. `app/main.qml` importa essa entrada. O arquivo de entrada fica na raiz da ilha porque o Quickshell resolve os diretórios de módulos a partir da pasta da configuração.

Os diretórios de módulos QML do Quickshell não aceitam hífen. Por isso, a máquina de estados fica em `core/statemachine/`.

## Superfície única

`app/shell/IslandWindow.qml` cria um único `PanelWindow`:

| Propriedade | Valor |
|---|---|
| Âncoras | topo, esquerda e direita |
| Altura | altura da tela |
| Fundo | transparente |
| Camada | `WlrLayer.Overlay` |
| Namespace | `rice-island` |
| Zona exclusiva | `ExclusionMode.Ignore` |
| Foco de teclado | `None` em `IDLE` e `COMPACT`; `OnDemand` quando o destino é `EXPANDED` |

A janela mantém tamanho fixo. Dentro dela, `components/IslandSurface.qml` desenha um único retângulo cuja largura, altura e raio mudam durante as transições. A posição horizontal é `(largura da tela − largura da superfície) / 2`, e o topo fica a 15 px da borda superior. Assim, os três estados pertencem à mesma forma e permanecem centralizados, com o alinhamento superior preservado.

O conteúdo é recortado pelo contorno arredondado por meio de `MultiEffect` com máscara.

No Hyprland, foi observada uma única camada com namespace `rice-island`, de 1920 × 1080, no nível overlay. A área reservada do monitor permaneceu `[0, 0, 0, 0]`.

## Região de entrada

`QsWindow.mask` recebe uma `Region` vinculada ao item `inputArea`. Esse item acompanha a hitbox calculada por `IslandGeometry.hitbox`.

- Em `IDLE`, a hitbox mede 44 × 44 px e fica centralizada sobre o círculo de 30 × 30 px.
- Em `COMPACT` e `EXPANDED`, a região acompanha a superfície visível.
- Durante a transição, a região acompanha as dimensões atuais da superfície.

A área transparente fora dessa região não recebe os eventos de ponteiro da ilha.

## Foco e clique externo

`HyprlandFocusGrab` fica ativo enquanto o destino é `EXPANDED` e o clique externo está habilitado. A janela da ilha é a única listada no grab. Quando o grab é liberado por uma interação externa, o sinal `cleared` solicita o recolhimento.

O foco de teclado sob demanda é usado apenas no estado expandido. Escape é tratado por um `Shortcut` com contexto `Qt.WindowShortcut`, ativo em `EXPANDED`.

## Seleção de tela

Há uma ilha para uma tela-alvo. A escolha segue esta ordem:

1. O monitor indicado por `RICE_ISLAND_SCREEN`.
2. O monitor focado do Hyprland no início do processo.
3. A primeira tela disponível.

A escolha permanece estável enquanto a tela selecionada existir. Se ela desaparecer, `refreshScreen` escolhe outra tela. A janela recebe `targetScreen`, e a máquina de estados não depende do monitor. Uma versão futura com várias ilhas pode instanciar uma janela por tela sem alterar a máquina de estados.

## Componentes

| Caminho | Responsabilidade |
|---|---|
| `shell.qml` | Seleção de tela, comandos IPC, sequência de transições e configuração por ambiente |
| `app/shell/IslandWindow.qml` | Janela Layer Shell, região de entrada, ponteiro, teclado, clique externo e telemetria |
| `core/statemachine/` | Estados públicos e regras de transição |
| `core/transitions/` | Animação de largura, altura e raio a partir dos valores atuais |
| `core/geometry/` | Dimensões, posição e hitbox |
| `core/events/` | Modelo e simulador de eventos temporários |
| `core/interaction/` | Clique, rolagem, Escape e clique externo |
| `components/IslandSurface.qml` | Superfície visual única, recorte e visibilidade do conteúdo |
| `components/compact/`, `components/expanded/`, `components/shared/` | Conteúdo demonstrativo |
| `design/tokens/` | Cores, dimensões e movimento |
| `scripts/island_cli.py` | Comandos `rice island` |

O diretório `integrations/` previsto na estrutura inicial não foi criado, porque esta etapa não conecta serviços externos e não havia arquivo com responsabilidade própria para ele.

## Comunicação com o Core

`core/rice_core/cli/platform_commands.py` registra o comando `island` em `PLATFORM_COMMANDS`, inclui suas ações na árvore de autocompletar e encaminha os argumentos para `rice-experience/island/scripts/island_cli.py`.

O controle da ilha em execução usa o `IpcHandler` com alvo `island`, chamado por `qs ipc call`. Os comandos de simulação alteram apenas o estado simulado da ilha.

A ilha não consulta a API local do Core nesta etapa. Os eventos vêm do simulador local.
