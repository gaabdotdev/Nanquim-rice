# RICE Island — Fase 03: relatório de implementação

Data: 2026-12-21. Versão: 0.3.0. Ambiente: Debian, Hyprland 0.55.2, Wayland, Quickshell 0.3.0, monitor HDMI-A-1 1920 × 1080, escala 1,00.

A auditoria inicial está em `PHASE-03-AUDIT.md`. A arquitetura e os contratos estão em `PHASE-03-ARCHITECTURE.md`.

## Funcionalidades

| Item | Situação | Evidência |
|---|---|---|
| Cinco tabs: Início, Conectividade, Mídia, Sistema e Atividade | PASS | `test_phase03_runtime.py`: cada tab selecionável; capturas `docs/evidence/phase03/expanded-*.png` |
| Navegação por tabs preserva o painel e permite voltar a Início | PASS | teste de integração da Fase 03 |
| Expansão contextual a partir de mídia, volume, notificação e rede | PASS | teste de integração da Fase 03 |
| Clique em IDLE abre Início | PASS | teste de integração da Fase 03, por IPC `click` |
| Notificação selecionada abre seus detalhes em Atividade | PASS | teste de integração da Fase 03 |
| Evento recebido com o painel aberto não troca a tab e aparece como pendente | PASS | teste de integração da Fase 03; `expanded-pending-event.png` |
| Evento crítico não troca a tab ativa | PASS | teste de integração da Fase 03 |
| Superfície persistente e três estados | PASS | integração da Fase 01: 54 PASS; `idle.png`, `compact-media.png` |
| Início com conexão, mídia, volume, energia, notificações e atividades | PASS | `expanded-inicio.png` |
| Conectividade com estado real de Wi-Fi, Ethernet e Bluetooth | PASS | providers lidos no ambiente; Wi-Fi sem interface e Bluetooth sem adaptador aparecem como indisponíveis |
| Conexão e desconexão de Wi-Fi e Bluetooth | PARTIAL | ações implementadas com validação e confirmação; não executadas no ambiente porque não há interface Wi-Fi nem adaptador Bluetooth. Somente redes Wi-Fi com perfil salvo são acionáveis; o RICE Core recusa redes novas fora de um terminal interativo, e essas redes indicam a conexão pelas configurações do sistema |
| Descoberta e pareamento Bluetooth | BLOCKED | não oferecidos; a interface informa que não estão disponíveis |
| Mídia com MPRIS, capa, progresso, controles e letras | PASS | integração da Fase 02: 30 PASS; `expanded-midia.png` |
| Alternância entre players | PARTIAL | seletor implementado para mais de um player; havia apenas um player MPRIS durante a validação |
| Áudio: volume, mute, saída, microfone e entrada | PARTIAL | estado real exibido; ações validadas por testes com respostas simuladas; alterações reais de volume e mute não foram executadas |
| Brilho | PARTIAL | leitura real por `ddcutil`, 1%; alteração real não executada |
| Energia e perfil | PARTIAL | perfil `performance` e perfis disponíveis lidos; bateria ausente aparece como indisponível; troca de perfil exige confirmação e não foi executada |
| Atividade: histórico de notificações, jobs e benchmarks | PASS | `expanded-atividade.png`; histórico do mako, `jobs.list` e arquivos de benchmark |
| Downloads e agentes externos | BLOCKED | nenhum provider disponível; apresentados como indisponíveis |
| EvolveLoop | NOT TESTED | integração opcional; não implementada |
| Normalização, classes P0–P3, deduplicação, agrupamento, coalescência, expiração e limite de fila | PASS | `test_navigation.js`: 77 PASS; `test_coordinator.js`: 80 PASS; integração da Fase 03 |
| Proteção contra starvation | PASS | implementada com limite de 8 s; o teste confirma que um evento de mídia antigo na fila passa à frente de uma notificação importante mais recente |
| Transições entre tabs e mudança de altura | PASS | 162 quadros amostrados, mediana 13,36 ms, máximo 14,16 ms, nenhum quadro acima de 20 ms |
| Movimento reduzido | PASS | teste de integração da Fase 03 |
| Dimensões de tela diferentes | PASS | dimensões lógicas simuladas de 1280 × 720, 800 × 600 e 560 × 480; painel dentro dos limites, com rolagem quando necessário |
| Escala diferente de 1,00 | NOT TESTED | o monitor usa escala 1,00 |
| Múltiplos monitores | BLOCKED | apenas um monitor conectado |
| Navegação real por teclado e ponteiro | NOT TESTED | atalhos e foco implementados; o teclado virtual não alcançou a ilha sem foco e `/dev/uinput` não permite escrita pelo usuário |
| Falha de um provider isolada | PASS | `test_system_providers.py` |
| RICE Core indisponível | PASS | adaptador executado com socket inexistente; seções informam indisponibilidade e a ação é recusada; `core-unavailable.txt` |
| Reinicialização do adaptador | PASS | dados marcados como indisponíveis durante a queda e recuperados depois; teste de integração da Fase 03 |
| Assinatura de áudio encerrada com o adaptador | PASS | teste de integração da Fase 03 |
| Reinicialização da sessão gráfica | NOT TESTED | a sessão não foi reiniciada |
| Credenciais e operações privilegiadas | PASS | senhas de Wi-Fi não são solicitadas; ações restritas à lista permitida; adaptador executado sem root |
| Testes automatizados existentes | PASS | `docs/evidence/phase03/validate.txt`; suíte do RICE Core: 267 testes, OK |

## Testes automatizados

| Suíte | Resultado |
|---|---|
| Máquina de estados | 70 PASS |
| Geometria | 106 PASS |
| Eventos da Fase 01 | 121 PASS |
| Coordenador de eventos | 80 PASS |
| Modelo de mídia | 40 PASS |
| Navegação e eventos da Fase 03 | 77 PASS |
| Seleção de player | 12 OK |
| Classificação de letras | 19 OK |
| Providers e ações de sistema | 24 OK |
| Integração da Fase 01 | 54 PASS |
| Integração da Fase 02 | 30 PASS |
| Adaptador da plataforma | 40 PASS |
| Integração da Fase 03 | 58 PASS |
| RICE Core | 267 testes, OK; saída em `docs/evidence/phase03/core-tests.txt` |

## Desempenho

Mesma máquina e mesma sessão. Os valores do adaptador incluem o processo `pactl subscribe`.

| Cenário | Antes, Quickshell CPU | Depois, Quickshell CPU | Antes, Quickshell RSS | Depois, Quickshell RSS | Antes, adaptador RSS | Depois, adaptador RSS |
|---|---:|---:|---:|---:|---:|---:|
| IDLE em repouso, 10 s | 0,4% | 0,3% | 221,8 MiB | 231,0 MiB | 41,2 MiB | 46,8 MiB |
| Cem eventos de volume | 8,31% | 7,18% | 217,1 MiB | 231,0 MiB | 41,1 MiB | 46,8 MiB |

Depois da Fase 03:

| Cenário | Quickshell CPU | Quickshell RSS |
|---|---:|---:|
| EXPANDED, tab Início, 10 s | 0,2% | 231,0 MiB |
| EXPANDED, tab Mídia, 10 s | 0,4% | 230,9 MiB |
| EXPANDED, tab Sistema, 10 s | 0,3% | 230,9 MiB |
| EXPANDED, tab Atividade, 10 s | 0,3% | 230,9 MiB |
| Troca de tabs consecutivas, 8,38 s | 3,82% | 230,9 MiB |
| 200 atualizações de progresso com painel aberto, 8,21 s | 7,06% | 231,0 MiB |

O comando IPC de troca de tab respondeu em 40,6 ms de mediana e 42,0 ms no máximo, em 20 amostras. Esse tempo inclui a inicialização do processo `qs` usado para enviar o comando.

Arquivos: `docs/evidence/phase03/performance-before-idle.json`, `performance-phase02.json` e `performance-after.json`.

## Limitações e problemas conhecidos

- A memória residente do Quickshell aumentou cerca de 9 MiB e a do adaptador cerca de 5,6 MiB em relação à medição anterior.
- Wi-Fi e Bluetooth não têm hardware neste computador. As ações correspondentes não puderam ser exercitadas com dispositivos reais.
- O brilho é controlado por DDC/CI com `ddcutil`. A leitura observada foi 1%.
- A entrada padrão de áudio é o monitor da saída. A tab Sistema mostra o microfone encontrado e informa essa condição.
- Downloads e agentes externos não têm provider.
- Eventos que aguardam na fila expiram conforme sua duração quando a ilha não está em uso. Fora de uma interação, um evento de baixa prioridade pode expirar antes de a promoção por espera ocorrer. Durante a interação ou com o painel aberto, a validade dos eventos na fila é renovada.
- O estado do adaptador registrou em `platform.lastError` a mensagem `TypeError: GLib.MainLoop.new() takes exactly 2 arguments (0 given)`. Os serviços `dbus` e `system-bus` continuaram disponíveis, e uma execução isolada do adaptador não reproduziu a mensagem. A origem não foi identificada.
- A ativação e a desativação do adaptador Bluetooth não têm controle na interface. O estado de ativação aparece quando há adaptador.
- A instância em execução foi iniciada com `RICE_ISLAND_OUTSIDE_CLICK=0`, como nas fases anteriores. O clique externo não fecha essa instância.
- O arquivo inesperado `rice-experience/island/?` continua presente e não foi alterado.
- O diretório `.evolveloop/`, criado pela consulta `evolve status` durante a auditoria, continua não rastreado.
- A documentação de encerramento da Fase 02 listada na auditoria continua pendente. As capturas da Fase 02 foram copiadas para `docs/evidence/phase02/`.
- As capturas finais das cinco tabs, feitas depois dos últimos ajustes, estão em `docs/evidence/phase03/final-*.png`.
- Trinta processos `pactl subscribe` órfãos, deixados por adaptadores anteriores, foram encerrados. Os novos adaptadores encerram sua assinatura ao terminar.

## Execução

```bash
rice island start
rice island status
rice island dev state expanded
qs -p rice-experience/island/shell.qml ipc call island tab sistema
qs -p rice-experience/island/shell.qml ipc call island systemStatus
rice island stop
```

Variáveis de ambiente:

| Variável | Efeito |
|---|---|
| `RICE_ISLAND_PLATFORM=0` | desativa o adaptador da plataforma |
| `RICE_ISLAND_SIMULATION=1` | desativa integrações reais e recusa ações |
| `RICE_ISLAND_REDUCED_MOTION=1` | ativa movimento reduzido |
| `RICE_ISLAND_OUTSIDE_CLICK=0` | desativa o fechamento por clique externo |
| `RICE_ISLAND_SCREEN_WIDTH`, `RICE_ISLAND_SCREEN_HEIGHT` | substituem as dimensões lógicas da tela |
| `RICE_API_SOCKET` | caminho do socket da API local do RICE Core |

Validação:

```bash
bash rice-experience/island/scripts/validate.sh
```

## Recuperação

Backup anterior à Fase 03: `/home/gaab/.rice-backups/rice-island-phase03-before-20261221-090930/`.

O arquivo compactado contém o diretório `island/` na raiz. A extração precisa ocorrer dentro de `rice-experience/`. A extração não remove arquivos criados durante a Fase 03, por isso o diretório atual é movido para uma cópia antes da restauração.

```bash
rice island stop
cd /home/gaab/.rice-backups/rice-island-phase03-before-20261221-090930
sha256sum -c SHA256SUMS
tar -tzf rice-experience-island.tar.gz | head
cd /home/gaab/Documentos/gitHub/RICE
mv rice-experience/island rice-experience/island.phase03-saved
tar -xzf /home/gaab/.rice-backups/rice-island-phase03-before-20261221-090930/rice-experience-island.tar.gz -C rice-experience
cp /home/gaab/.rice-backups/rice-island-phase03-before-20261221-090930/platform_commands.py core/rice_core/cli/platform_commands.py
rice island start
```

A cópia `rice-experience/island.phase03-saved` preserva o estado da Fase 03. Para voltar a ele, encerre a ilha, troque os dois diretórios e inicie a ilha novamente. A versão guardada no backup é `0.2.0`.

Se o adaptador parar, a interface reinicia o processo com espera progressiva de até 15 s e mostra os dados do sistema como indisponíveis até a reconexão.
