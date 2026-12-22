# Módulo network

Conectividade pelo NetworkManager, usando `nmcli`. O módulo não cria outro gerenciador de rede.

## Comandos

```bash
rice network status
rice network wifi status
rice network wifi scan
rice network wifi connect SSID
rice network wifi disconnect
rice network wifi reconnect
rice network wifi forget PERFIL
rice network wifi enable
rice network wifi disable
rice network wifi signal
rice network wifi profiles
rice network wifi monitor

rice network ethernet status
rice network ethernet interfaces
rice network ethernet diagnostics
rice network ethernet profiles
rice network ethernet set-static PERFIL --address 192.168.1.50/24 --gateway 192.168.1.1
rice network ethernet set-dhcp PERFIL
rice network ethernet set-dns PERFIL 1.1.1.1

rice network dns exemplo.org
rice network routes
rice network diagnose
rice network ping 192.168.1.1
rice network traceroute exemplo.org
rice network public-ip

rice network benchmark
rice network benchmark --lan --host 192.168.1.10
rice network benchmark --lan --host 192.168.1.10 --reverse
rice network history
rice network compare
rice network report
```

A senha de Wi-Fi é solicitada pelo `nmcli --ask`, em terminal interativo. Ela não é aceita como argumento e não é registrada.

Alterações de conexão, exclusão de perfis e mudanças de IP ou DNS exigem confirmação. Perfis alterados têm as propriedades não secretas salvas antes da mudança.

O histórico fica em `$XDG_STATE_HOME/rice/network/`.

## Dependências opcionais

| Ferramenta | Pacote | Uso |
|---|---|---|
| iperf3 | `iperf3` | Benchmark de rede local |
| LibreSpeed CLI | `librespeed-cli` | Benchmark de internet |
| Ookla Speedtest CLI | distribuído pelo fornecedor | Benchmark de internet |
| Wavemon | `wavemon` | Monitoramento de Wi-Fi |

Nenhuma delas é instalada automaticamente. Quando ausentes, o comando informa a indisponibilidade e termina com código 3.

Neste computador não há interface Wi-Fi. Os comandos de Wi-Fi informam essa ausência.

Referência: https://networkmanager.pages.freedesktop.org/NetworkManager/
