# Compatibilidade

## Ambiente observado

| Item | Valor |
|---|---|
| Distribuição | Debian GNU/Linux 13 (trixie), `/etc/debian_version` 13.5 |
| Kitty | 0.41.1, pacote `0.41.1-2+deb13u1` |
| kitty-shell-integration | `0.41.1-2+deb13u1` |
| kitty-terminfo | `0.41.1-2+deb13u1` |
| Shell de login | `/usr/bin/fish` |
| Hyprland | 0.55.2 |
| Sessão gráfica | Wayland, `wayland-1` |
| CAVA | 0.10.4, ligado a PipeWire e PulseAudio |
| Áudio | PipeWire e pipewire-pulse ativos |

## Recursos do Kitty

| Recurso | Situação no Kitty 0.41.1 | Versão de introdução | Uso no módulo |
|---|---|---|---|
| `kitten @` | Disponível | Anterior à versão instalada | Controle remoto das instâncias próprias |
| `kitten hints` | Disponível | Anterior à versão instalada | URLs, caminhos, cópia e editor |
| `kitten icat` | Disponível | Anterior à versão instalada | Imagens e pré-visualização |
| `kitten diff` | Disponível | Anterior à versão instalada | Comparação de arquivos e Git |
| `kitten unicode-input` | Disponível | Anterior à versão instalada | `ctrl+shift+u` |
| `kitten ssh` | Disponível | Anterior à versão instalada | `kitten ssh usuario@host` |
| Painel | Disponível como `kitty +kitten panel` | Anterior à versão instalada | Painéis de CAVA, Btop, monitor e shell |
| Sessões de inicialização | Disponíveis com `kitty --session` | Anterior à versão instalada | Quatro sessões do módulo |
| `kitten quick-access-terminal` | Indisponível | 0.42.0 | Alternativa com instância única e Hyprland |
| `save_as_session` e troca de sessão | Indisponíveis | 0.43.0 | `rice-terminal session save` a partir de `kitten @ ls` |
| `kitten choose-files` | Indisponível | 0.45.0 | Alternativa com fzf |
| Paleta nativa de comandos | Indisponível | 0.46.0 | `rice-terminal shortcuts` em `ctrl+shift+f3` |
| `kitten dnd` | Indisponível | 0.47.0 | Arrastar arquivos para a janela do Kitty |

`kitten panel --help` responde que `panel` não é um subcomando conhecido. O arquivo do painel existe em `/usr/lib/kitty/kittens/panel/main.py` e é executado por `kitty +kitten panel`.

As versões de introdução foram obtidas do changelog oficial do Kitty.

## Painéis no Hyprland

A ajuda de `kitty +kitten panel` informa que margens, camadas e política de foco no Wayland funcionam em compositores com o protocolo wlr layer shell.

Os quatro painéis foram abertos no Hyprland 0.55.2 e apareceram em `hyprctl layers`, no nível 1, associado à camada `bottom`.

## Versões e pacotes

O instalador não atualiza o Kitty e não adiciona repositórios externos. Quando um recurso depende de versão mais nova, ele informa a versão necessária, a versão instalada e a alternativa.

Os pacotes usados são os do Debian. `yazi` não tem candidato nos repositórios habilitados.

## Sessões e portal

`xdg-desktop-portal` 1.20.3, `xdg-desktop-portal-gtk` e `xdg-desktop-portal-hyprland` estão instalados. O salvamento implementado por `rice-terminal session save` escreve o arquivo no caminho informado e não usa diálogo do portal.

## Referências

- https://sw.kovidgoyal.net/kitty/
- https://sw.kovidgoyal.net/kitty/kittens_intro/
- https://sw.kovidgoyal.net/kitty/kittens/panel/
- https://sw.kovidgoyal.net/kitty/kittens/quick-access-terminal/
- https://sw.kovidgoyal.net/kitty/remote-control/
- https://sw.kovidgoyal.net/kitty/sessions/
- https://sw.kovidgoyal.net/kitty/kittens/choose-files/
- https://sw.kovidgoyal.net/kitty/kittens/hints/
- https://sw.kovidgoyal.net/kitty/changelog/
