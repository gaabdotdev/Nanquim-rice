# 05 — Linha de base de performance

Prioridade: P1.

Resultado: **PASS**. Os valores abaixo foram medidos na sessão ativa em 2026-12-20, entre 16:41 e 16:43, horário local.

## Hardware e sistema

| Item | Valor |
|---|---|
| CPU | AMD Ryzen 5 5500, 6 núcleos, 12 threads |
| GPU | AMD Navi 33, Radeon RX 7600 |
| Disco | EGON T2 240G, SATA |
| Memória total | 31988 MiB |
| Swap total | 11809 MiB |
| Sistema | Debian 13, kernel 6.12.88+deb13-amd64 |
| Sessão | Hyprland 0.55.2, Wayland |
| Tempo ligado no início da medição | 7 h 51 min |

## Condições

A sessão estava em uso normal. Estavam abertos o Brave, com várias abas, o Kitty e o agente desta auditoria. Também estavam em execução MySQL, Redis, Tailscale e um servidor Next.js.

Não houve carga artificial além dos próprios comandos medidos. Os números representam o sistema completo nessa condição, incluindo aplicações do usuário.

Ferramentas: `free`, `/proc/stat`, `/proc/loadavg`, `ps`, `systemctl`, `systemd-analyze`, Hyperfine 1.19.0 e `hyprctl`.

## Recursos em idle

### CPU

Dez amostras de 1 segundo, calculadas a partir de `/proc/stat`:

```text
2.26 1.25 2.76 1.92 2.17 2.42 1.01 1.09 1.25 1.76
```

| Métrica | CPU ocupada |
|---|---:|
| Média | 1,79% |
| Mínimo | 1,01% |
| Máximo | 2,76% |

Load average às 16:41:43: 0,27, 0,52 e 0,80.

### Memória

Cinco amostras:

| Amostra | Memória usada (MiB) | Memória disponível (MiB) | Swap usada (MiB) |
|---:|---:|---:|---:|
| 1 | 10375 | 21613 | 0 |
| 2 | 10362 | 21625 | 0 |
| 3 | 10349 | 21639 | 0 |
| 4 | 10333 | 21655 | 0 |
| 5 | 10336 | 21651 | 0 |
| Média | 10351 | 21636,6 | 0 |

Variação da memória usada entre as amostras: 42 MiB.

### Processos e serviços

| Item | Quantidade |
|---|---:|
| Processos | 423 |
| Serviços de usuário em execução | 25 |
| Serviços do sistema em execução | 36 |

## Inicialização do sistema

| Etapa | Tempo |
|---|---:|
| Firmware | 19,080 s |
| Loader | 9,325 s |
| Kernel | 5,869 s |
| Userspace | 40,894 s |
| Total do boot | 1 min 15,169 s |
| `graphical.target` | 40,893 s no userspace |
| Gerenciador systemd do usuário | 1,515 s |

O tempo entre o login e a sessão Hyprland pronta não foi medido separadamente.

## Inicialização de processos e comandos

Hyperfine: 3 execuções de aquecimento e 15 execuções medidas por comando.

| Comando | Tipo | Média (ms) | Desvio padrão (ms) | Mínimo (ms) | Máximo (ms) |
|---|---|---:|---:|---:|---:|
| `kitty --version` | Inicialização do executável | 1,22 | 0,14 | 1,03 | 1,57 |
| Janela do Kitty até aparecer em `hyprctl clients` | Inicialização da janela, 7 execuções | 421,42 | 6,48 | 414,17 | 432,96 |
| `fish -c exit` | Shell não interativo | 24,59 | 0,50 | 23,95 | 25,96 |
| `fish -i -c exit` | Shell interativo | 45,50 | 0,81 | 44,34 | 47,17 |
| `fish -l -i -c exit` | Shell interativo de login | 47,91 | 0,81 | 46,49 | 49,72 |
| `starship prompt` | Geração do prompt | 1,85 | 0,18 | 1,64 | 2,25 |
| `rice --version` | Inicialização da CLI | 156,01 | 6,21 | 150,40 | 168,74 |
| `rice status` | Operação da CLI | 170,93 | 3,35 | 167,31 | 177,56 |
| `rice doctor` | Diagnóstico completo | 2155,76 | 31,32 | 2136,43 | 2259,00 |
| `fish -c 'complete -C "rice "'` | Autocomplete | 24,08 | 0,34 | 23,43 | 24,64 |
| `rice-terminal status` | Operação do terminal | 15,53 | 0,38 | 15,14 | 16,60 |

A medição da janela do Kitty iniciou `kitty --class rice-perf-N --title rice-perf-N sleep 30` e consultou `hyprctl clients` a cada 5 ms. As sete janelas de teste foram encerradas depois. Ao final, restaram as janelas anteriores: Kitty no workspace 2 e Brave no workspace 1.

## Processos residentes da sessão

| Processo | PID | CPU | RSS (KiB) |
|---|---:|---:|---:|
| Hyprland | 2703 | 0,9% | 186852 |
| Kitty | 1287722 | 0,5% | 172160 |
| Xwayland | 2897 | 0,0% | 92784 |
| xdg-desktop-portal-hyprland | 3256 | 0,0% | 68864 |
| udiskie | 2851 | 0,0% | 53628 |
| xdg-desktop-portal-gtk | 3198 | 0,0% | 52204 |
| hyprpolkitagent | 497233 | 0,0% | 42436 |
| wireplumber | 1534 | 0,0% | 41360 |
| xdg-desktop-portal | 3030 | 0,0% | 21948 |
| pipewire | 1526 | 0,0% | 15856 |
| pipewire-pulse | 1537 | 0,0% | 14948 |
| pipewire, filter-chain | 1530 | 0,0% | 5360 |

Os maiores consumidores de memória eram processos do Brave, MySQL, o agente da auditoria e Node.

## Observações

- O observador de eventos do RICE estava parado. Não havia processo residente de eventos do RICE.
- `rice doctor` informou um observador externo da área de transferência, PID 3616, executando `wl-paste --type text --watch`. Ele não foi iniciado pelo RICE.
- `rice --version` leva em média 156 ms. A inicialização do interpretador Python e a descoberta dos módulos fazem parte desse tempo.
- `rice doctor` leva em média 2,16 s porque consulta o estado de todos os módulos e serviços.
- Nenhuma funcionalidade foi desativada para reduzir os números.

## Observação posterior à linha de base

A linha de base acima foi medida antes da correção das notificações. Depois dessa correção, havia um processo `mako`, PID 1355582, com 0,0% de CPU e RSS de 18404 KiB na leitura de `ps`. Esse processo não estava presente durante as medições da linha de base.

## Referência para a camada visual

Use esta linha de base para comparar o consumo depois da construção visual, mantendo condições semelhantes de aplicações abertas.

Dados brutos:

- [evidence/performance-startup.json](evidence/performance-startup.json)
- [evidence/performance-startup.md](evidence/performance-startup.md)
- [evidence/kitty-window-startup.json](evidence/kitty-window-startup.json)
- [evidence/idle-cpu.txt](evidence/idle-cpu.txt)
