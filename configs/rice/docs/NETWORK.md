# Network Center

O módulo `network` usa o NetworkManager por meio do `nmcli`. O NetworkManager está ativo nesta máquina.

## Estado

```bash
rice network status
rice network ethernet status
rice network ethernet interfaces
rice network ethernet diagnostics
rice network ethernet profiles
rice network wifi status
```

Estado observado: `enp8s0` conectada ao perfil `Wired connection 1`, 1000 Mb/s, duplex completo, DHCP, gateway 192.168.1.1 e DNS 192.168.1.1.

Não há interface Wi-Fi. `rice network wifi status` termina com código 3 e informa que nenhuma interface Wi-Fi foi encontrada.

## Wi-Fi

```bash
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
```

A senha é solicitada pelo `nmcli --ask`. O comando não aceita senha como argumento. Desconexão, exclusão de perfil e desativação do Wi-Fi exigem confirmação. `--dry-run` mostra a operação sem executá-la.

`rice network wifi monitor` abre o Wavemon quando ele está instalado. O Wavemon não está instalado.

## Configuração de Ethernet

```bash
rice network ethernet set-static PERFIL --address 192.168.1.50/24 --gateway 192.168.1.1 --dns 192.168.1.1
rice network ethernet set-dhcp PERFIL
rice network ethernet set-dns PERFIL 192.168.1.1
rice network ethernet set-dns PERFIL --automatic
```

As alterações exigem confirmação e salvam o perfil antes da modificação. Use `--dry-run` para revisar.

## DNS e conectividade

```bash
rice network dns debian.org
rice network routes
rice network ping 192.168.1.1
rice network traceroute 1.1.1.1
rice network diagnose
rice network public-ip
```

O diagnóstico separa problemas de interface, gateway, DNS e acesso à internet. O endereço público só é consultado por `rice network public-ip`.

## Benchmarks

```bash
rice network benchmark
rice network benchmark --tool librespeed-cli
rice network benchmark --tool speedtest --accept-license
rice network benchmark --lan --host 192.168.1.10
rice network benchmark --lan --host 192.168.1.10 --reverse
rice network benchmark --lan --host 192.168.1.10 --udp
```

O benchmark de internet aceita Ookla Speedtest CLI e LibreSpeed CLI. O LibreSpeed CLI está no Debian como `librespeed-cli`. O Ookla Speedtest CLI é distribuído pelo fornecedor sob licença própria; a aceitação da licença só é enviada com `--accept-license`.

O benchmark de rede local usa iPerf3 e exige `--host`. O servidor só é iniciado em primeiro plano com `--server`, confirmação e endereço de bind local por padrão.

`iperf3`, `librespeed-cli` e `speedtest` não estão instalados. Esses comandos terminam com código 3.

## Histórico

```bash
rice network history
rice network history --json
rice network compare
rice network report
```

Arquivos:

```text
$XDG_STATE_HOME/rice/network/
├── benchmarks/
│   ├── internet.jsonl
│   └── lan.jsonl
└── diagnostics/
    └── history.jsonl
```

O histórico fica fora do repositório. O `.gitignore` exclui arquivos `*.jsonl`.
