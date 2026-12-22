# Módulo screenshots

Capturas de tela com grim e slurp, cópia com wl-clipboard e gravação com wf-recorder.

```bash
rice screenshots capture
rice screenshots full
rice screenshots region
rice screenshots region --geometry "0,0 800x600"
rice screenshots clipboard
rice screenshots window
rice screenshots monitor HDMI-A-1
rice screenshots full --clipboard
rice screenshots status
rice screenshots list

rice screenshots record start
rice screenshots record start --region
rice screenshots record start --monitor HDMI-A-1 --audio
rice screenshots record status
rice screenshots record stop
```

As capturas são salvas no diretório de imagens do XDG, em `Screenshots`, com nome `rice-AAAAMMDD-HHMMSS.png`. As gravações usam o diretório de vídeos do XDG, em `Gravações`. Os diretórios podem ser alterados em `config/screenshots.yaml`.

A captura da janela usa a geometria da janela ativa informada pelo Hyprland.

A gravação só começa por comando. O RICE inicia `wf-recorder --no-damage`. No wf-recorder 0.5.0, o modo padrão só processa quadros quando a tela muda e, durante o teste com a tela estática, não encerrou após SIGINT. Com `--no-damage`, o SIGINT encerrou o processo e o arquivo ficou com duração válida.

`record stop` envia SIGINT ao processo iniciado pelo RICE. O processo só é sinalizado se ainda for o wf-recorder registrado. Depois do encerramento, o arquivo é verificado com `ffprobe`. Se ele não existir ou não tiver duração válida, o comando termina com código 1.

Atalhos do Hyprland: `PRINT` captura região, `SHIFT + PRINT` a tela, `CTRL + PRINT` copia uma região e `ALT + PRINT` captura a janela ativa.
