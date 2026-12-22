# Módulo application-defaults

Consulta e alteração dos aplicativos padrão pelos mecanismos XDG.

```bash
rice defaults status
rice defaults list
rice defaults get text/plain
rice defaults candidates image/png
rice defaults set text/plain org.gnome.TextEditor.desktop
rice defaults terminal
rice defaults terminal kitty.desktop
rice defaults history
rice defaults restore
```

As categorias consultadas estão em `config/categories.yaml`: navegador, editor de texto, PDF, imagens, mídia, diretórios e terminal.

Alterações exigem confirmação. Antes de cada alteração, `mimeapps.list` ou `xdg-terminals.list` é copiado para `$XDG_STATE_HOME/rice/application-defaults/backups/`. `rice defaults restore` recupera o backup mais recente de `mimeapps.list`.

O módulo não instala aplicativos nem gerenciador de arquivos. A associação de `inode/directory` é apenas consultada.
