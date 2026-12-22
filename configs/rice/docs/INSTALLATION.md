# Instalação

## Requisitos

- Debian.
- Python 3 com PyYAML (`python3-yaml`).
- Hyprland e Kitty.

O comando pode ser executado diretamente do repositório:

```bash
cd ~/Documentos/gitHub/RICE
./rice --help
./rice doctor
```

## Revisar o plano

```bash
./rice install --dry-run
./rice config diff
./rice config validate
```

O dry-run lista cada destino, a ação planejada e os pacotes ausentes. Nenhum arquivo é alterado.

Na configuração ativa desta máquina, `~/.config/hypr/hyprland.lua` já existe e não é gerenciado pelo RICE. O plano mostra esse arquivo como conflito.

## Instalar

```bash
./rice install
./rice install hyprland
./rice install core
./rice install terminal
```

Quando há conflito, a instalação termina com código 5 e não altera arquivos. Para substituir os conflitos depois de salvar backup:

```bash
./rice install --replace-conflicts --dry-run
./rice install --replace-conflicts --yes
```

A substituição exige `--yes` ou confirmação em terminal interativo. O conteúdo anterior é salvo em `$XDG_STATE_HOME/rice/backups/`.

`./rice install core` cria o link `~/.local/bin/rice` para o executável do repositório. Esse diretório precisa estar no `PATH` para chamar `rice` sem o caminho.

A configuração instalada do Hyprland passa a valer após `hyprctl reload`. O deployment não executa o reload.

## Instalação por módulo

```bash
./rice install hyprland
./rice install network
./rice install media
./rice install health
./rice install power
./rice install security
./rice install clipboard
./rice install screenshots
./rice install devices
./rice install notifications
./rice install context-manager
./rice install terminal
```

Módulos sem arquivos de deployment informam que nenhum arquivo precisa ser instalado, porque suas funções são executadas diretamente a partir do repositório. O comando lista os pacotes opcionais ausentes. Se faltar um pacote ou comando obrigatório, o código de saída é 3.

O módulo de terminal usa o instalador existente `modules/terminal/install.sh`. Na instalação geral, ele só é executado após confirmação ou com `--with-terminal`.

## Pacotes

Pacotes ausentes são listados e não são instalados automaticamente. A instalação de pacotes obrigatórios só ocorre com:

```bash
./rice install --install-packages
```

Essa opção pede confirmação e usa `sudo apt-get install`. Nenhum repositório externo é adicionado.

Pacotes opcionais ausentes nesta máquina: `iperf3`, `librespeed-cli`, `wavemon`, `mako-notifier`, `smartmontools`, `nvme-cli` e `hyprlock`.

## Atualizar

```bash
./rice update --dry-run
./rice update
```

Links que já apontam para o repositório refletem as alterações feitas nos arquivos-fonte. Cópias gerenciadas são atualizadas quando a origem muda. Alterações externas são tratadas como conflito.

## Verificar

```bash
./rice deployment verify
./rice deployment status
```

A verificação detecta links quebrados, links que apontam para outro destino, arquivos substituídos e alterações externas. Código 1 indica erro de integridade; código 5 indica modificação externa.

## Backup e restauração

```bash
./rice backup
./rice backup --list
./rice restore --dry-run
./rice restore --yes
./rice restore ID_DO_BACKUP --yes
./rice config restore --yes
./rice deployment uninstall --yes
```

A restauração remove os arquivos gerenciados e devolve o conteúdo que existia antes da instalação. Arquivos modificados externamente são preservados e o comando termina com código 5. `--force` restaura também esses arquivos, depois de salvá-los em um backup de segurança.

Diretórios vazios criados pelo deployment são removidos na restauração. Diretórios que já existiam ou que contêm outros arquivos permanecem.

## Serviços de usuário

As unidades `rice-events.service` e `rice-hypridle.service` são instaladas como links em `~/.config/systemd/user/`. Elas não são habilitadas automaticamente.

```bash
systemctl --user daemon-reload
systemctl --user start rice-events.service
```

## Estado da instalação nesta máquina

Em 20 de dezembro de 2026 às 15:37, `./rice install core` criou o link `~/.local/bin/rice`, que aponta para `/home/gaab/Documentos/gitHub/RICE/rice`. O manifesto de deployment registra somente esse link.

As configurações do Hyprland e dos demais módulos não foram aplicadas à configuração ativa. O deployment dessas configurações, a idempotência, a detecção de alterações e a restauração foram executados em diretórios pessoais temporários.
