# RICE Island

A RICE Island é uma superfície persistente, centralizada no topo da tela, que muda entre três estados:

| Estado | Geometria | Conteúdo |
|---|---|---|
| `IDLE` | 30 × 30 px, raio 15 px | Nenhum |
| `COMPACT` | 540 × 30 px, raio 15 px | Mídia, volume, notificação ou evento do sistema |
| `EXPANDED` | `min(600, largura da tela − 30)` px, altura adaptável, raio 26 px | Cabeçalho, tabs Início, Conectividade, Mídia, Sistema e Atividade |

Versão da ilha: `0.3.0`. RICE Core: `0.2.0`. A implementação usa Quickshell 0.3.0, Qt 6.8.2 e Wayland Layer Shell no Hyprland 0.55.2.

Os três estados são geometrias da mesma superfície visual, dentro de uma única janela Layer Shell com namespace `rice-island`.

A tab aberta ao expandir depende da origem da expansão. O clique em `IDLE` abre Início. Enquanto o painel está aberto, eventos recebidos não trocam a tab ativa e aparecem como pendentes.

## Uso

```bash
rice island
rice island status
rice island start
rice island stop
rice island restart

rice island dev
rice island dev state idle
rice island dev state compact
rice island dev state expanded

rice island dev simulate volume
rice island dev simulate notification
rice island dev simulate media
rice island dev simulate device

rice island dev transitions
rice island dev reset
rice island dev cancel
rice island dev tall on
rice island dev reduced-motion on

qs -p rice-experience/island/shell.qml ipc call island tab sistema
qs -p rice-experience/island/shell.qml ipc call island systemStatus
qs -p rice-experience/island/shell.qml ipc call island systemRefresh
```

`rice island` sem ação inicia a ilha.

## Inicialização com a sessão

A ilha inicia com a sessão do Hyprland, sem comandos manuais. O arquivo `~/.config/hypr/modules/autostart.lua`, cuja fonte está em `modules/hyprland/session/autostart.lua`, executa no evento `hyprland.start`:

```bash
systemctl --user start rice-daemon.socket
systemctl --user start rice-island.service
```

A unidade `systemd/user/rice-island.service` executa o Quickshell em primeiro plano com `rice-experience/island/shell.qml` e `--no-duplicate`. Ela está vinculada em `~/.config/systemd/user/rice-island.service`. O início fica a cargo do autostart do Hyprland, porque `graphical-session.target` permanece inativo nesta sessão e o gerenciador de usuário inicia `default.target` antes da sessão gráfica.

A unidade `systemd/user/rice-daemon.socket` está habilitada em `sockets.target` e disponibiliza a API local do RICE Core. Uma conexão nesse socket inicia `rice-daemon.service`.

Os comandos `rice island start` e `rice island stop` continuam disponíveis para iniciar ou encerrar a ilha durante a sessão. Depois de `rice island stop`, a ilha volta na próxima inicialização da sessão.

A prévia que percorre as seis transições pode ser iniciada com:

```bash
rice-experience/island/scripts/preview.sh
```

No estado expandido, Ctrl+Tab e Ctrl+Shift+Tab mudam de tab, e Alt+1 a Alt+5 selecionam a tab correspondente. Escape recolhe o painel.

## Validação

```bash
bash rice-experience/island/scripts/validate.sh
```

O script executa os testes unitários, verifica a sintaxe e, quando a ilha está em execução, executa os testes de integração por IPC.

## Variáveis de ambiente

| Variável | Efeito |
|---|---|
| `RICE_ISLAND_SCREEN` | Nome do monitor de destino |
| `RICE_ISLAND_INITIAL_STATE` | Estado inicial: `IDLE`, `COMPACT` ou `EXPANDED` |
| `RICE_ISLAND_REDUCED_MOTION=1` | Transições imediatas |
| `RICE_ISLAND_TALL_CONTENT=1` | Conteúdo expandido alto, para testar a rolagem |
| `RICE_ISLAND_OUTSIDE_CLICK=0` | Desativa o recolhimento por clique externo |
| `RICE_ISLAND_SCREEN_WIDTH`, `RICE_ISLAND_SCREEN_HEIGHT` | Dimensões lógicas simuladas para verificar a responsividade |
| `RICE_ISLAND_PLATFORM=0` | Desativa o adaptador da plataforma |
| `RICE_ISLAND_SIMULATION=1` | Desativa integrações reais e recusa ações |
| `RICE_API_SOCKET` | Caminho do socket da API local do RICE Core |

## Documentação

- [Auditoria do ambiente](docs/ENVIRONMENT-AUDIT.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Máquina de estados](docs/STATE-MACHINE.md)
- [Geometria](docs/GEOMETRY.md)
- [Movimento](docs/MOTION-SPECIFICATION.md)
- [Interações](docs/INTERACTIONS.md)
- [Testes](docs/TESTING.md)
- [Resultados dos testes](docs/TEST-RESULTS.md)
- [Relatório de implementação da Fase 01](docs/IMPLEMENTATION-REPORT.md)
- [Auditoria da Fase 02](docs/PHASE-02-AUDIT.md)
- [Auditoria inicial da Fase 03](docs/PHASE-03-AUDIT.md)
- [Arquitetura e contratos da Fase 03](docs/PHASE-03-ARCHITECTURE.md)
- [Relatório de implementação da Fase 03](docs/PHASE-03-IMPLEMENTATION-REPORT.md)
