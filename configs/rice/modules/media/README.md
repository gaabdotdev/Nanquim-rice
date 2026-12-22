# Módulo media

Controle de mídia por MPRIS, reprodução atual, capas, letras e integração opcional com a Spotify Web API.

## Comandos

```bash
rice media status
rice media status --json
rice media players
rice media play
rice media pause
rice media play-pause
rice media next
rice media previous
rice media stop
rice media volume
rice media seek
rice media artwork
rice media artwork --cache-status
rice media artwork --clear-cache
rice media lyrics
rice media lyrics --sync
rice media lyrics --json

rice media spotify status
rice media spotify login
rice media spotify current
rice media spotify devices
rice media spotify logout
```

## Fontes

- Metadados e controles: MPRIS pelo D-Bus da sessão.
- Letras: LRCLIB. O resultado informa a correspondência encontrada. Quando não há resultado confiável, o comando informa que nenhuma letra foi encontrada.
- Capas: cache em `$XDG_CACHE_HOME/rice/media/artwork`, com verificação de formato e limite de tamanho.
- Spotify: a integração principal é o MPRIS. A Web API é opcional, usa OAuth com PKCE e guarda tokens no Secret Service.

A configuração fica em `config/media.yaml`. O Client ID do Spotify pode ser definido em `~/.config/rice/media.local.yaml`, que está ignorado pelo Git. Nenhum token é gravado no repositório.

Os eventos de mídia são publicados pelo observador de eventos a partir dos sinais MPRIS.

Referências:
- https://specifications.freedesktop.org/mpris-spec/latest/
- https://developer.spotify.com/documentation/web-api/
- https://lrclib.net/docs
