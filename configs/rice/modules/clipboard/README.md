# Módulo clipboard

Área de transferência Wayland com wl-clipboard e histórico opcional pelo cliphist.

```bash
rice clipboard status
printf '%s' "texto" | rice clipboard copy
rice clipboard paste
rice clipboard types
rice clipboard selection
rice clipboard history
rice clipboard history --show-content
rice clipboard search TEXTO
rice clipboard decode ID
rice clipboard clear
rice clipboard pause
rice clipboard resume
rice clipboard enable
rice clipboard disable
rice clipboard watch start
rice clipboard watch stop
rice clipboard watch status
```

O conteúdo é copiado pela entrada padrão, para não aparecer na lista de processos.

A listagem do histórico oculta o conteúdo por padrão. `--show-content` mostra uma prévia limitada.

`scripts/store.sh` entrega o conteúdo ao cliphist somente quando o histórico está habilitado e a captura não está pausada. O observador do RICE só inicia com `rice clipboard watch start`.

Observadores iniciados fora do RICE são listados em `rice clipboard status` e não são encerrados nem controlados pela pausa.

`rice clipboard clear` pede confirmação e salva uma cópia do banco do cliphist em `$XDG_STATE_HOME/rice/clipboard/backups/`, com permissão 0600.

O conteúdo nunca é enviado a serviços externos.

Configuração: `config/clipboard.yaml`, instalada em `~/.config/rice/clipboard.yaml`.
