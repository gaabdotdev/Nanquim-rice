# 02 — Auditoria de deployment e rastreabilidade

Prioridade: P0.

Resultado: **PASS com limitações documentadas**.

Os arquivos gerenciados pelo RICE têm origem identificada no repositório. A configuração ativa do Hyprland é externa ao deployment e permanece preservada.

## Comandos executados

| Comando | Código | Resultado |
|---|---:|---|
| `rice config validate` | 0 | `Configuração válida.` A validação também confere a configuração ativa do Hyprland e a integridade dos arquivos do terminal. |
| `rice config deploy --dry-run` | 0 | Plano exibido; `Dry-run: nenhum arquivo foi alterado.` Um conflito em `~/.config/hypr/hyprland.lua`. |
| `rice config diff` | 0 | Diferenças entre o repositório e os destinos declarados. |
| `rice deployment verify` | 5 | Ao final: 83 entradas gerenciadas íntegras e 1 conflito externo. O código 5 indica o conflito. Antes da instalação das notificações, eram 81 entradas íntegras. |
| `rice deployment status` | 0 | Ao final: `managed_files: 83`, incluindo 3 entradas do manifesto do Core e 80 entradas do terminal. |
| `rice terminal experience verify` | 0 | Todos os arquivos e blocos da experiência: OK. |
| `rice terminal experience diff` | 0 | `Nenhuma diferença entre o repositório e os destinos gerenciados.` |
| `rice install terminal --dry-run` | 0 | Nenhuma alteração prevista. |

Os comandos solicitados existem no projeto.

## Estado inicial da rastreabilidade

O manifesto `~/.local/state/rice/deployment/manifest.json` registrava apenas:

| Módulo | Origem | Destino | Método |
|---|---|---|---|
| core | `/home/gaab/Documentos/gitHub/RICE/rice` | `/home/gaab/.local/bin/rice` | symlink |

`rice deployment verify` mostrava somente essa entrada. `rice status --json` informava `managed_files: 1`.

O terminal possui registros próprios:

- `~/.local/state/rice-terminal/installed-files.tsv`, do instalador funcional.
- `~/.local/state/rice/terminal/experience/manifest.json`, da experiência Deep Atlantic.

Esses arquivos eram verificáveis pelos comandos do terminal, mas não apareciam no inventário do Core.

## Correção de rastreabilidade

`core/rice_core/deployment/inventory.py` reúne os registros do terminal com o manifesto do Core.

`rice deployment verify` e `rice deployment status` passam a listar:

- entradas do manifesto do Core;
- arquivos e blocos do instalador funcional do terminal;
- arquivos e blocos da experiência do terminal;
- conflitos entre destinos declarados e arquivos externos existentes.

Cada entrada informa origem, destino, módulo, método, estado, hash e responsável pelo gerenciamento.

Os instaladores do terminal não foram reescritos. O inventário apenas lê seus registros. A desinstalação do Core continua limitada às entradas do manifesto do Core, para não remover arquivos administrados pelo terminal.

## Inventário dos arquivos gerenciados

Resumo:

| Responsável | Entradas | Estado |
|---|---:|---|
| core-deployment | 3 | OK |
| terminal-installer | 45 | OK |
| terminal-experience | 35 | OK |
| external | 1 | CONFLICT |

Métodos das 80 entradas do terminal: 44 cópias, 32 links simbólicos e 4 blocos gerenciados.

O link `~/.local/bin/rice-terminal` aponta para a cópia `~/.local/share/rice-terminal/bin/rice-terminal`. Essa cópia tem o mesmo conteúdo de `modules/terminal/bin/rice-terminal`.

Os blocos gerenciados ficam em arquivos que também contêm configurações do usuário: `~/.config/kitty/kitty.conf`, `~/.gitconfig` e `~/.ssh/config`. A origem indicada para cada bloco é o instalador que o gera.

| Source | Destination | Module | Deployment | Status | Hash | Ownership |
|---|---|---|---|---|---|---|
| `/home/gaab/Documentos/gitHub/RICE/rice` | `/home/gaab/.local/bin/rice` | core | symlink | OK | `54cdc1aba1a258c990c1bfa76a36b24d9e0f272e94f1469a71c7b308cb575f82` | core-deployment |
| `/home/gaab/Documentos/gitHub/RICE/modules/notifications/config/mako/config` | `/home/gaab/.config/mako/config` | notifications | symlink | OK | `95632b6ffbf585959acd1ab901a88069e62f4782373ce19e9172e5b3ed760eed` | core-deployment |
| `/home/gaab/Documentos/gitHub/RICE/modules/notifications/config/dbus-1/services/fr.emersion.mako.service` | `/home/gaab/.local/share/dbus-1/services/fr.emersion.mako.service` | notifications | symlink | OK | `991293b331e910581f130d47e3740711bd5a000b9f64d4f820a22d9e9736a2b3` | core-deployment |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/deep-atlantic` | `/home/gaab/.config/kitty/rice/deep-atlantic` | terminal | symlink | OK | `af5dc111fc378aae033fa8d0ac08da13ef558cfc246ef6f6ad8ffc4308da4bb1` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/media.conf` | `/home/gaab/.config/kitty/rice/sessions/media.conf` | terminal | symlink | OK | `bb2bd1ede0c2a47ea92b829caa39f0f45c5f8569ee5b9ec667a3bf1f27f52790` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/assets/deep-atlantic` | `/home/gaab/.config/rice-terminal/deep-atlantic` | terminal | symlink | OK | `b6c0f2164689e60c0dd370c0c5b33c11559c3567befaa64bd4cbb6953683752a` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/starship/starship.toml` | `/home/gaab/.config/starship/starship.toml` | terminal | symlink | OK | `a18261681e73dab884860254533396db31663e4e30c4308d2af5debf881c8b7f` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/atuin/config.toml` | `/home/gaab/.config/atuin/config.toml` | terminal | symlink | OK | `2c7ccc6d07e7dceda218c848160c983e8230fd3d5ffe080a93b953f2f6334397` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/atuin/themes/deep-atlantic.toml` | `/home/gaab/.config/atuin/themes/deep-atlantic.toml` | terminal | symlink | OK | `e240e3aef1a81e1ae1ac5f092375373b9d09034bb7e1070f6258b609a28473ed` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/fzf/config` | `/home/gaab/.config/fzf/config` | terminal | symlink | OK | `2d2a92e5878cf574c23242e4e58279d67b993683eb79f551df17e1baaf0c2aaa` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/mise/config.toml` | `/home/gaab/.config/mise/config.toml` | terminal | symlink | OK | `72c2d6a9abea687ee5f5d2a592023802723c3218c3fed239e6a13d16f0f5b9d4` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/carapace/config.yaml` | `/home/gaab/.config/carapace/config.yaml` | terminal | symlink | OK | `1fb007ae15778734db5629a0ed20631aa066eaf125cc76ee9411750c68dd58d2` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/btop/btop.conf` | `/home/gaab/.config/btop/btop.conf` | terminal | copy | OK | `06c42941190f3dc0a6bbbc4fc492228072658c44337fe3d93dd4b015d219896a` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/btop/themes/deep-atlantic.theme` | `/home/gaab/.config/btop/themes/deep-atlantic.theme` | terminal | symlink | OK | `b856ac3780bc867557211dcd375602f9b27497b89dbcc4cd1f25e193af3640ad` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/cava/config` | `/home/gaab/.config/cava/config` | terminal | symlink | OK | `39d3e47823f92f2775dc18f533b24db70d56ec9beff2b9b58e96204b1cab6790` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/fastfetch/config.jsonc` | `/home/gaab/.config/fastfetch/config.jsonc` | terminal | symlink | OK | `ffde01ec9e8d3a96981eaaedcb5e9c0fa3cc003be9ba59c7d717aaf1ac6a2b87` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/bat/config` | `/home/gaab/.config/bat/config` | terminal | symlink | OK | `4c54d565d8a15b1425bedbde0dc35ad4a528a409604201602d7db16815212e2c` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/eza/theme.yml` | `/home/gaab/.config/eza/theme.yml` | terminal | symlink | OK | `b78e1f8d9c908335bd84fe61c9e9155218cc5ff864562bfe5ac9583caf0ea246` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/delta/deep-atlantic.gitconfig` | `/home/gaab/.config/rice-terminal/git/deep-atlantic.gitconfig` | terminal | symlink | OK | `31f01744ae6f04857ff57ffa9dd00ac00483b85f3b57dbbfe00ed44151e0fe18` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/ssh/config` | `/home/gaab/.config/rice-terminal/ssh/config` | terminal | symlink | OK | `e7da303b51c85164dfea58f610cbd637dab54efe92594bc3adb198d7a9143f85` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/config/ssh/hosts.example` | `/home/gaab/.config/rice-terminal/ssh/hosts.example` | terminal | symlink | OK | `4846c5649e41e2b3f057e375ee37b57c561b442907579b2a20e16d7bacbd3b3d` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/common/abbreviations.conf` | `/home/gaab/.config/rice-terminal/abbreviations.conf` | terminal | symlink | OK | `d69a152de87cb1484cb3bc85625204f041abe265e5c3b0421bca269a6fcf7258` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/conf.d/zz-rice-experience.fish` | `/home/gaab/.config/fish/conf.d/zz-rice-experience.fish` | terminal | symlink | OK | `675b138ec63229280e61e89a8e1f89134d4fab21d64e2643d505ff0b943dbc6c` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/completions/rice-carapace.fish` | `/home/gaab/.config/fish/completions/rice-carapace.fish` | terminal | symlink | OK | `d82daa00c36a6cd118ed71df958393cce41a419d592241de0b997590fa37dea7` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/pickers/command-palette.sh` | `/home/gaab/.config/rice-terminal/command-palette.sh` | terminal | symlink | OK | `1dc66c6fed8d5ef7324b7b77aa80181db834fc89a0d539340673061a7b96e64e` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/benchmarks/benchmark.sh` | `/home/gaab/.config/rice-terminal/benchmark.sh` | terminal | symlink | OK | `7a786b173b372cfb8358a6ecc2d10f30cc406f361abe442aa1bc24a0ff2fc032` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/cproj.fish` | `/home/gaab/.config/fish/functions/cproj.fish` | terminal | symlink | OK | `9fb24ee63def779593f0eb307464ee36189dd86a43fdc2782a25a4c2b0ad504c` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/dpick.fish` | `/home/gaab/.config/fish/functions/dpick.fish` | terminal | symlink | OK | `ed797fe3246c2399759e2391cbcb74cc4050e4eda21a973bbb1cec2b60ea2928` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/gb.fish` | `/home/gaab/.config/fish/functions/gb.fish` | terminal | symlink | OK | `18d30b8f29111e22feb47806b35f72fd0181f0c8f6fbe386f0842c162bbadc7a` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/gdiffpick.fish` | `/home/gaab/.config/fish/functions/gdiffpick.fish` | terminal | symlink | OK | `b8feafb68bf1f21c1f3b3a69f0a3d87d66d9ae11df9873a08adaea0a029a233b` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/jpick.fish` | `/home/gaab/.config/fish/functions/jpick.fish` | terminal | symlink | OK | `d70d775cc15eabce9d3fe0b68537153742360edf781acd8bf41996ed4b42d663` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/proc.fish` | `/home/gaab/.config/fish/functions/proc.fish` | terminal | symlink | OK | `62f91bab1b8604eb40d64fca35d8313aaffafb6ebeac92f1a44c5af4a8a11b77` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/sshpick.fish` | `/home/gaab/.config/fish/functions/sshpick.fish` | terminal | symlink | OK | `eae7d6e1053921e84a6b68a0d283e4a506722b19912d217816b72ad5f2e8f68a` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/svc.fish` | `/home/gaab/.config/fish/functions/svc.fish` | terminal | symlink | OK | `110d1c5eee780d30cc0ff666132353cb9be06b49be6b54fe3ed68dac43322650` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/functions/gconflict.fish` | `/home/gaab/.config/fish/functions/gconflict.fish` | terminal | symlink | OK | `736702370e92f2030544ce0243a83ec01afdbe1cda4b93a93c20a99037450b13` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/experience/deploy.py` | `/home/gaab/.config/kitty/kitty.conf` | terminal | managed-block | OK | `73c651704b047c54d03594eafc596352f59429fa93b5b16fce8eab4c67f4712d` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/experience/deploy.py` | `/home/gaab/.gitconfig` | terminal | managed-block | OK | `000f9450c7fbcb9ad9ed7573b2b766609fa9969b724bedc241fd285515c4ee8d` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/experience/deploy.py` | `/home/gaab/.ssh/config` | terminal | managed-block | OK | `e262049e32c4a5115f8ee854f02faaf471c7f8eb7d9d2703b7f463dc2dc200f7` | terminal-experience |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/bin/rice-terminal` | `/home/gaab/.local/bin/rice-terminal` | terminal | symlink | OK | `e98ee8797418c16d9b8fa98ea5e995eaafc265d34b7321e6ac4a48c90d3e427b` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/rice/kitty.conf` | `/home/gaab/.config/kitty/rice/kitty.conf` | terminal | copy | OK | `1b93d678f34e2df705ec2f2b082d0908f0ff994503352c2ba821d0d65da21239` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/rice/modules/functionality.conf` | `/home/gaab/.config/kitty/rice/modules/functionality.conf` | terminal | copy | OK | `5429ebc58814b434bbb96e5e93e25e222cd580d9c61f494b09d12e581bb4555d` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/rice/modules/shell-integration.conf` | `/home/gaab/.config/kitty/rice/modules/shell-integration.conf` | terminal | copy | OK | `3aa16bf2382f5ce56f426a872d651a7c9cdb05790345f14c6346e6dd1b49b105` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/rice/modules/keybinds.conf` | `/home/gaab/.config/kitty/rice/modules/keybinds.conf` | terminal | copy | OK | `b4de1eb8ade3aa13dcde4b77ff0e5fb12f5ba684df20496dd0c0ffc9bbb2e40e` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/rice/modules/sessions.conf` | `/home/gaab/.config/kitty/rice/modules/sessions.conf` | terminal | copy | OK | `4b9b91b6ad62cec13b69150c47701bead9fb731215bcaeda09c8e4bf1b90c944` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/general.conf` | `/home/gaab/.config/kitty/rice/sessions/general.conf` | terminal | copy | OK | `db8be4a7a5a7ee16d5250e98a55629792f2d2f6f06080502bd9749a3b7e4712f` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/development.conf` | `/home/gaab/.config/kitty/rice/sessions/development.conf` | terminal | copy | OK | `bc01b9a70d683b3f9087a62809282b467b4630a9c9b70e3f14431942ab18a9dc` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/homelab.conf` | `/home/gaab/.config/kitty/rice/sessions/homelab.conf` | terminal | copy | OK | `6d4104fc9a6834ff5cbb79d78cd5e48a1cf09be442132369b783bcda4d82d15b` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/ai-lab.conf` | `/home/gaab/.config/kitty/rice/sessions/ai-lab.conf` | terminal | copy | OK | `ba8ea2750f66999b577569f3af312aef19cd27cc38d9a20e4acf57cdf9d3909c` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/profiles/remote-control.conf` | `/home/gaab/.config/kitty/rice/profiles/remote-control.conf` | terminal | copy | OK | `8c46f565746d7b7f878fbf2c0617e2a0a2a95573bb2d005369406902c8b1ced2` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/quick-access-terminal.conf` | `/home/gaab/.config/kitty/rice/quick-access-terminal.conf` | terminal | copy | OK | `95dcc7e3d556327eda58764e9adecaf6002144ac9a724953a0eabb7ad5251dd3` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/install.sh` | `/home/gaab/.config/kitty/kitty.conf` | terminal | managed-block | OK | `73c651704b047c54d03594eafc596352f59429fa93b5b16fce8eab4c67f4712d` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/bin/rice-terminal` | `/home/gaab/.local/share/rice-terminal/bin/rice-terminal` | terminal | copy | OK | `6d3e75291f81a50132446b1b9cd08c3f97fbe4bc1c8d64cacd29de90291cfeaa` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/experience/deploy.py` | `/home/gaab/.local/share/rice-terminal/experience/deploy.py` | terminal | copy | OK | `228505305e0558cc283489964fabb17563c567b691526761037b8c1199835910` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/experience/deploy.sh` | `/home/gaab/.local/share/rice-terminal/experience/deploy.sh` | terminal | copy | OK | `e4d5b070408de86e74f0c4a906804b7e383d662fcae3d41bbeffca8f1c1dbfad` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/profiles/remote-control.conf` | `/home/gaab/.local/share/rice-terminal/kitty/profiles/remote-control.conf` | terminal | copy | OK | `8c46f565746d7b7f878fbf2c0617e2a0a2a95573bb2d005369406902c8b1ced2` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/ai-lab.conf` | `/home/gaab/.local/share/rice-terminal/kitty/sessions/ai-lab.conf` | terminal | copy | OK | `ba8ea2750f66999b577569f3af312aef19cd27cc38d9a20e4acf57cdf9d3909c` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/development.conf` | `/home/gaab/.local/share/rice-terminal/kitty/sessions/development.conf` | terminal | copy | OK | `bc01b9a70d683b3f9087a62809282b467b4630a9c9b70e3f14431942ab18a9dc` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/general.conf` | `/home/gaab/.local/share/rice-terminal/kitty/sessions/general.conf` | terminal | copy | OK | `db8be4a7a5a7ee16d5250e98a55629792f2d2f6f06080502bd9749a3b7e4712f` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/homelab.conf` | `/home/gaab/.local/share/rice-terminal/kitty/sessions/homelab.conf` | terminal | copy | OK | `6d4104fc9a6834ff5cbb79d78cd5e48a1cf09be442132369b783bcda4d82d15b` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/sessions/media.conf` | `/home/gaab/.local/share/rice-terminal/kitty/sessions/media.conf` | terminal | copy | OK | `519b5614c410f07600c856f5738506b10c89af694d60343fab472e965eb731b1` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/automation/kitty-rc.sh` | `/home/gaab/.local/share/rice-terminal/scripts/automation/kitty-rc.sh` | terminal | copy | OK | `2121d8973adb5ec58356002a8419b79da6771af0a2f2e2905fcc388ec191d285` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/automation/quick-access.sh` | `/home/gaab/.local/share/rice-terminal/scripts/automation/quick-access.sh` | terminal | copy | OK | `750003b297f678348f82dbd61c6168333d5eb73726cfeef899e7202b1236b571` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/automation/session.sh` | `/home/gaab/.local/share/rice-terminal/scripts/automation/session.sh` | terminal | copy | OK | `abf671967c692f771f405187d42510c90b9b1cc4a69ea0d80bda1fa6ba6268b4` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/benchmarks/benchmark.sh` | `/home/gaab/.local/share/rice-terminal/scripts/benchmarks/benchmark.sh` | terminal | copy | OK | `eebce253fb343b47201289056e22d1f9e23344312872f8bb289406c59b7a03a2` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/panel/btop.sh` | `/home/gaab/.local/share/rice-terminal/scripts/panel/btop.sh` | terminal | copy | OK | `7d734121853e070d4615b759b3685faa433d5784041e680f29fb60f2f6068137` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/panel/cava.sh` | `/home/gaab/.local/share/rice-terminal/scripts/panel/cava.sh` | terminal | copy | OK | `d4560e04d36f0a6c4c47b323a57ba73255f926cf5605b42279c5124e21771da0` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/panel/monitor.sh` | `/home/gaab/.local/share/rice-terminal/scripts/panel/monitor.sh` | terminal | copy | OK | `4da152d2217267c538deb98b4a1d76acf92bfe2eeb00b7a3f213fbd08d660277` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/panel/shell.sh` | `/home/gaab/.local/share/rice-terminal/scripts/panel/shell.sh` | terminal | copy | OK | `5b899422e45bf6e477f7e17e97985262f3f485d42a16d9049dd564fdb0256516` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/pickers/command-palette.sh` | `/home/gaab/.local/share/rice-terminal/scripts/pickers/command-palette.sh` | terminal | copy | OK | `bd95726112ef78ba34dbc48da40c021744d70b7802945e1a0d3bdc2d446ece0b` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/utilities/choose-files.sh` | `/home/gaab/.local/share/rice-terminal/scripts/utilities/choose-files.sh` | terminal | copy | OK | `32f0ae2920dc1b0bd8a647db2829fc8dbba0e6672081f8800eba91a113243cf5` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/utilities/git-kitty-diff.sh` | `/home/gaab/.local/share/rice-terminal/scripts/utilities/git-kitty-diff.sh` | terminal | copy | OK | `d3c32137cc04c48be87d4cc593ebb3a659331a5206115e1aa1b389e2f9779618` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/utilities/graphics-test.sh` | `/home/gaab/.local/share/rice-terminal/scripts/utilities/graphics-test.sh` | terminal | copy | OK | `846b59d04defd48a9559d423c3033f9a54986db0b55d7d97a09cac471f4c3ae2` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/utilities/session-from-ls.py` | `/home/gaab/.local/share/rice-terminal/scripts/utilities/session-from-ls.py` | terminal | copy | OK | `350c7b3c59c164fe2c9342dfa6b736a9751debe53b8b8c7dfac139083f7b280c` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/utilities/shader.sh` | `/home/gaab/.local/share/rice-terminal/scripts/utilities/shader.sh` | terminal | copy | OK | `67c645cb542db1f58fb106544345eabf684fd943677e3e681db9c1ca4963bf40` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/utilities/system-monitor.sh` | `/home/gaab/.local/share/rice-terminal/scripts/utilities/system-monitor.sh` | terminal | copy | OK | `9c86c9c1f359a89b36abc1e23d25364e0a0be4f6cec928c8e4ebb1e6e6776c09` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/tests/fixtures/opaque.png` | `/home/gaab/.local/share/rice-terminal/tests/fixtures/opaque.png` | terminal | copy | OK | `ab228bbb6ad25406f4341fa6a246b198a5053108c0e11d2d496566daaa07b987` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/tests/fixtures/transparent.png` | `/home/gaab/.local/share/rice-terminal/tests/fixtures/transparent.png` | terminal | copy | OK | `fc05d61d6033504f5ec5f2c60579b7bdf1586c461bc75d1ab1b43e5fe44783ac` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/justfile` | `/home/gaab/.local/share/rice-terminal/justfile` | terminal | copy | OK | `a416d26605fd5118a0a66be282133c8a8c145eb4a5ba1a81c10214d94e700832` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/kitty/quick-access-terminal.conf` | `/home/gaab/.local/share/rice-terminal/kitty/quick-access-terminal.conf` | terminal | copy | OK | `95dcc7e3d556327eda58764e9adecaf6002144ac9a724953a0eabb7ad5251dd3` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/scripts/validate-kitty.py` | `/home/gaab/.local/share/rice-terminal/scripts/validate-kitty.py` | terminal | copy | OK | `417b316ac5cef9bb13c3a9abac0e6368ace3cbaebcafd9bd8c7ae53926b26201` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/conf.d/rice-terminal.fish` | `/home/gaab/.config/fish/conf.d/rice-terminal.fish` | terminal | copy | OK | `f222ddfa3bf082f69629f16f0363402c5c413602de1e189b4c3b1ccf1c829678` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/completions/bat.fish` | `/home/gaab/.config/fish/completions/bat.fish` | terminal | copy | OK | `b0fd676f162b1fe7dffb68cd1321214a9bcf4f8ac543cb365f3f6c91122e285e` | terminal-installer |
| `/home/gaab/Documentos/gitHub/RICE/modules/terminal/shell/fish/completions/fdfind.fish` | `/home/gaab/.config/fish/completions/fdfind.fish` | terminal | copy | OK | `24a5eec83575e7ff6e93dfaef22d2633101c0d99ca2bc93cb1a4eb5a270e200c` | terminal-installer |
| — (candidata no repositório: `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/hyprland.lua`) | `/home/gaab/.config/hypr/hyprland.lua` | hyprland | regular-file | CONFLICT | `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385` | external |

## Destinos declarados e ainda não implantados

O plano inicial de `rice config deploy --dry-run` continha os destinos abaixo. Durante a auditoria, somente os dois destinos do módulo de notificações foram implantados. O dry-run final informa `unchanged` para esses dois destinos.

| Source | Destination | Module | Deployment | Planned action | Status | Ownership |
|---|---|---|---|---|---|---|
| `/home/gaab/Documentos/gitHub/RICE/modules/clipboard/config/clipboard.yaml` | `/home/gaab/.config/rice/clipboard.yaml` | clipboard | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/hyprland.lua` | `/home/gaab/.config/hypr/hyprland.lua` | hyprland | symlink | conflict | CONFLICT | external |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/environment/xdg.lua` | `/home/gaab/.config/hypr/environment/xdg.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/environment/wayland.lua` | `/home/gaab/.config/hypr/environment/wayland.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/environment/applications.lua` | `/home/gaab/.config/hypr/environment/applications.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/environment/session.lua` | `/home/gaab/.config/hypr/environment/session.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/monitors/detection.lua` | `/home/gaab/.config/hypr/monitors/detection.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/monitors/profiles.lua` | `/home/gaab/.config/hypr/monitors/profiles.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/input/keyboard.lua` | `/home/gaab/.config/hypr/input/keyboard.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/input/mouse.lua` | `/home/gaab/.config/hypr/input/mouse.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/input/touchpad.lua` | `/home/gaab/.config/hypr/input/touchpad.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/workspaces/definitions.lua` | `/home/gaab/.config/hypr/workspaces/definitions.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/workspaces/rules.lua` | `/home/gaab/.config/hypr/workspaces/rules.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/terminal.lua` | `/home/gaab/.config/hypr/keybindings/terminal.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/navigation.lua` | `/home/gaab/.config/hypr/keybindings/navigation.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/window-management.lua` | `/home/gaab/.config/hypr/keybindings/window-management.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/workspaces.lua` | `/home/gaab/.config/hypr/keybindings/workspaces.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/media.lua` | `/home/gaab/.config/hypr/keybindings/media.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/hardware.lua` | `/home/gaab/.config/hypr/keybindings/hardware.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/utilities.lua` | `/home/gaab/.config/hypr/keybindings/utilities.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/keybindings/reserved.lua` | `/home/gaab/.config/hypr/keybindings/reserved.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/window-rules/functionality.lua` | `/home/gaab/.config/hypr/window-rules/functionality.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/window-rules/dialogs.lua` | `/home/gaab/.config/hypr/window-rules/dialogs.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/autostart/services.lua` | `/home/gaab/.config/hypr/autostart/services.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/autostart/applications.lua` | `/home/gaab/.config/hypr/autostart/applications.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/programs/defaults.lua` | `/home/gaab/.config/hypr/programs/defaults.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/integrations/terminal.lua` | `/home/gaab/.config/hypr/integrations/terminal.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/hyprland/config/integrations/services.lua` | `/home/gaab/.config/hypr/integrations/services.lua` | hyprland | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/media/config/media.yaml` | `/home/gaab/.config/rice/media.yaml` | media | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/notifications/config/mako/config` | `/home/gaab/.config/mako/config` | notifications | symlink | unchanged | OK | core-deployment |
| `/home/gaab/Documentos/gitHub/RICE/modules/notifications/config/dbus-1/services/fr.emersion.mako.service` | `/home/gaab/.local/share/dbus-1/services/fr.emersion.mako.service` | notifications | symlink | unchanged | OK | core-deployment |
| `/home/gaab/Documentos/gitHub/RICE/modules/screenshots/config/screenshots.yaml` | `/home/gaab/.config/rice/screenshots.yaml` | screenshots | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/system-services/config/hypridle/hypridle.conf` | `/home/gaab/.config/hypr/hypridle.conf` | system-services | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/system-services/config/hyprlock/hyprlock.conf` | `/home/gaab/.config/hypr/hyprlock.conf` | system-services | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/modules/system-services/config/xdg-desktop-portal/hyprland-portals.conf` | `/home/gaab/.config/xdg-desktop-portal/hyprland-portals.conf` | system-services | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/systemd/user/rice-hypridle.service` | `/home/gaab/.config/systemd/user/rice-hypridle.service` | system-services | symlink | create | NOT_DEPLOYED | declared, not deployed |
| `/home/gaab/Documentos/gitHub/RICE/systemd/user/rice-events.service` | `/home/gaab/.config/systemd/user/rice-events.service` | system-services | symlink | create | NOT_DEPLOYED | declared, not deployed |

## Integridade

| Verificação | Resultado |
|---|---|
| Links simbólicos quebrados nos diretórios de configuração do RICE | Nenhum encontrado |
| Referências a diretórios antigos GaabOS ou Noctis nas configurações ativas do Hyprland, Kitty e Fish | Nenhuma encontrada |
| Arquivos do terminal diferentes da origem | Nenhum |
| Origens dos arquivos gerenciados fora do repositório | Nenhuma |
| Conflito com arquivo externo | `~/.config/hypr/hyprland.lua` |
| Idempotência | Teste automatizado de instalação repetida do Hyprland em ambiente isolado: todas as ações `unchanged` |
| Detecção de conflito | A instalação sem autorização de substituição terminou com código 5 e preservou o arquivo existente |
| Preservação de alteração externa | A desinstalação preservou arquivo modificado externamente e terminou com código 5 |
| Rollback | Testado em ambiente isolado; detalhes em [06-recovery-audit.md](06-recovery-audit.md) |

## Configuração ativa do Hyprland

`~/.config/hypr/hyprland.lua` é um arquivo comum com SHA-256 `4a41b8c1d5cf45b47df839295fe2117a519bad77d9c1309366107432095a1385`.

Ele importa arquivos locais em `~/.config/hypr/modules/`:

| Arquivo ativo | Origem |
|---|---|
| `~/.config/hypr/hyprland.lua` | Configuração externa do usuário |
| `~/.config/hypr/modules/environment.lua` | Configuração externa do usuário |
| `~/.config/hypr/modules/monitor.lua` | Configuração externa do usuário |
| `~/.config/hypr/modules/input.lua` | Configuração externa do usuário |
| `~/.config/hypr/modules/keybinds.lua` | Configuração externa do usuário |
| `~/.config/hypr/modules/autostart.lua` | Configuração externa do usuário |
| `~/.config/hypr/scripts/screenshot-area.sh` | Script externo do usuário, chamado pelo atalho ativo |

Esses arquivos não são links para o repositório e não estão registrados como gerenciados pelo deployment. Eles estão incluídos no snapshot do ambiente.

A substituição exigiria `rice install hyprland --replace-conflicts --yes`. Ela não foi executada, porque mudaria a configuração ativa e a função de `SUPER + SHIFT + S`.

## Configurações externas e dependências

| Item | Classificação |
|---|---|
| `/usr/share/xdg-desktop-portal/hyprland-portals.conf` | Configuração do sistema: `default=hyprland;gtk` |
| `~/.config/xdg-desktop-portal/driftwm-portals.conf` | Arquivo do usuário com nome específico do DriftWM; não é gerenciado pelo RICE |
| `~/.config/kitty/theme.conf` | Configuração do usuário do Kitty, incluída no backup |
| `~/.config/fish/config.fish` | Configuração do usuário do Fish, incluída no backup |
| `/usr/lib/systemd/user/hyprpolkitagent.service` | Unidade do pacote, habilitada por link em `~/.config/systemd/user/graphical-session.target.wants/` |
| Configurações de rede do NetworkManager | Dependência do sistema; não gerenciada pelo RICE e não alterada |
| `~/.local/opt/mako-notifier/` | Dependência: pacote Debian `mako-notifier` 1.10.0-1 extraído localmente, SHA-256 `690ce199779e61252d59c7d62d8f27344e23f7eda67c0106ff7acaafae90e9b2` |
| `~/.local/bin/mako` | Link para `~/.local/opt/mako-notifier/usr/bin/mako` |
| `~/.local/bin/makoctl` | Link para `~/.local/opt/mako-notifier/usr/bin/makoctl` |

## Limitações

- A configuração ativa do Hyprland continua externa ao repositório.
- As configurações declaradas de Hyprland, serviços e módulos de clipboard, mídia e capturas não estão implantadas.
- `rice status --json` mantém o campo `managed_files` com a contagem do manifesto do Core, igual a 3. A contagem consolidada de 83 está em `rice deployment status --json`.
- Os executáveis do mako são dependências instaladas em `~/.local/opt/mako-notifier`. Eles não são arquivos-fonte do repositório. O banco de pacotes do Debian continua informando `mako-notifier` como não instalado.
- O arquivo de ativação do D-Bus usa o caminho absoluto `/home/gaab/.local/bin/mako`, correspondente ao usuário desta instalação.
- `rice deployment verify` termina com código 5 enquanto existir o conflito externo do Hyprland.
