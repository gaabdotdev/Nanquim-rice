# Solução de problemas

## Diagnóstico

```bash
./rice doctor
./rice doctor --verbose
./rice doctor --json
./rice doctor --module network
./rice doctor --only-problems
./rice doctor --output relatorio.json
./rice logs --lines 100
```

Cada item recebe `OK`, `WARNING`, `ERROR`, `NOT_AVAILABLE` ou `NOT_TESTED`.

## O comando rice não é encontrado

O link `~/.local/bin/rice` foi criado por `./rice install core` em 20 de dezembro de 2026 às 15:37 e aponta para o executável do repositório. Se o Fish voltar a informar que o comando não existe, confira o link com `ls -l ~/.local/bin/rice` e `rice deployment verify`. Dentro do repositório, o comando também pode ser executado como `./rice`.

## Conflito na instalação

Código 5 indica arquivo existente que não pertence ao RICE. Revise com `./rice install --dry-run` e `./rice config diff`. A substituição exige `--replace-conflicts --yes` e cria backup.

Nesta máquina, o conflito ocorre em `~/.config/hypr/hyprland.lua`.

## A configuração do Hyprland não mudou

O deployment não recarrega o Hyprland. Depois de instalar, confira com `Hyprland --verify-config` e aplique com `hyprctl reload`.

Erros da configuração ativa aparecem em `hyprctl configerrors` e no `rice doctor`.

## Link simbólico quebrado

`./rice deployment verify` mostra `ERROR` para links gerenciados quebrados. `./rice update` repara links gerenciados quebrados que apontam para a origem. Links quebrados que apontam para outro destino são preservados na restauração até o uso de `--force`.

## Notificações indisponíveis

Nenhum daemon possui `org.freedesktop.Notifications`, e o mako não está instalado. `rice notifications status` termina com código 3. O pacote Debian é `mako-notifier`. Depois da instalação, `rice notifications start` inicia o mako somente se nenhum daemon estiver registrado.

## Bloqueio de tela

`hyprlock` não está instalado. `rice lock` usa `swaylock`.

## Wi-Fi indisponível

Não há interface Wi-Fi. Os comandos de Wi-Fi terminam com código 3.

## Bluetooth indisponível

O serviço `bluetooth` está inativo e não há adaptador. O módulo não executa `bluetoothctl` enquanto o serviço está inativo, porque ele pode ficar sem resposta.

## Benchmarks indisponíveis

`iperf3`, `librespeed-cli` e `speedtest` não estão instalados. Os benchmarks terminam com código 3.

## Gravação de tela

O wf-recorder 0.5.0, sem `--no-damage`, não encerrou após SIGINT durante o teste com a tela sem alterações. O RICE inicia a gravação com `--no-damage`.

`rice screenshots record stop` verifica o arquivo com `ffprobe`. Se o arquivo não existir ou não tiver duração válida, o comando termina com código 1.

## Suspensão

A suspensão está mascarada e bloqueada pelo inibidor do homelab. O RICE não altera essa política.

## Histórico da área de transferência

O observador externo PID 3616 não foi iniciado pelo RICE. `rice clipboard pause` pausa somente a captura feita pelo script do RICE.
