# Exemplos de painéis

Os painéis usam `kitty +kitten panel`. No Kitty 0.41.1, `kitten panel` responde que o subcomando não é conhecido, enquanto `kitty +kitten panel` está disponível.

Nenhum painel é iniciado automaticamente.

```bash
rice-terminal panel cava
rice-terminal panel btop
rice-terminal panel monitor
rice-terminal panel shell

rice-terminal panel status
rice-terminal panel stop cava
rice-terminal panel stop all
```

Os mesmos painéis podem ser abertos pelos scripts:

```bash
scripts/panel/cava.sh
scripts/panel/btop.sh
scripts/panel/monitor.sh
scripts/panel/shell.sh
```

## Posição e camada

As opções de posição são funcionais e podem ser alteradas na chamada:

```bash
rice-terminal panel monitor --edge top
rice-terminal panel btop --edge left --columns 60
rice-terminal panel shell --edge none
rice-terminal panel cava --edge bottom --layer overlay
rice-terminal panel monitor --dry-run
```

Valores de `--edge`: `top`, `bottom`, `left`, `right`, `center`, `none` e `background`.

Valores de `--layer`: `background`, `bottom`, `top` e `overlay`.

Valores de `--focus`: `on-demand`, `exclusive` e `not-allowed`.

As bordas, camadas e margens do painel no Wayland dependem do protocolo wlr layer shell, suportado pelo Hyprland.

## Controle remoto

Cada painel cria um socket Unix em `$XDG_RUNTIME_DIR/rice-terminal/panel-NOME.sock-PID`, com permissão 600 e o perfil `socket-only`.

```bash
rice-terminal remote processes --instance panel-cava
rice-terminal remote text --instance panel-monitor
```
