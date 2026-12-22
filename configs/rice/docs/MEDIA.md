# Media Center

O módulo `media` controla players compatíveis com MPRIS. O `playerctl` 2.4.1 está instalado.

## Controle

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
rice media volume 0.5
rice media seek 10
rice media --player spotify status
```

`rice media status --json` informa player, estado, título, artista, álbum, duração, posição, URL quando disponível e dados da capa. Metadados ausentes aparecem como vazios ou nulos.

Na verificação, o player MPRIS disponível era `brave.instance13363`, com uma faixa pausada.

## Capa

```bash
rice media artwork
rice media artwork --json
```

A capa é copiada para `$XDG_CACHE_HOME/rice/media/artwork/`. O nome do arquivo é o SHA-256 do conteúdo. O limite por imagem é 5 MiB e o limite do cache é 100 MiB, conforme `modules/media/config/media.yaml`.

A capa observada tinha formato PNG, 150x83 pixels e 30019 bytes.

## Letras

```bash
rice media lyrics
rice media lyrics --sync
rice media lyrics --json
```

O provider é o LRCLIB. A consulta usa título, artista, álbum e duração. Uma letra só é apresentada como correspondente quando título e artista coincidem e a duração ou o álbum confirmam a correspondência. Resultados incertos são listados como candidatos, sem serem apresentados como a letra da faixa.

O cache fica em `$XDG_CACHE_HOME/rice/media/lyrics/`.

Para a faixa que estava no Brave, a consulta retornou código 3 e “nenhuma letra encontrada”.

## Spotify

A integração principal com o Spotify usa MPRIS quando o aplicativo disponibiliza o player. Nenhum player Spotify estava registrado durante a verificação.

A Spotify Web API é complementar e opcional. Ela está desativada em `modules/media/config/media.yaml`, e nenhum Client ID está configurado.

```bash
rice media spotify status
rice media spotify login
rice media spotify current
rice media spotify devices
rice media spotify control
rice media spotify logout
```

O login usa OAuth Authorization Code com PKCE e retorno em `http://127.0.0.1:8765/callback`. Os escopos padrão são `user-read-currently-playing` e `user-read-playback-state`. O escopo `user-modify-playback-state` só é solicitado quando o controle pela Web API é usado.

Os tokens ficam no Secret Service. O tratamento inclui token expirado, renovação, HTTP 204, 401, 403 e 429 com `Retry-After`, e dispositivo indisponível. O controle de reprodução pela Web API depende das condições atuais do Spotify, incluindo requisitos de conta Premium.

O login OAuth não foi executado, porque depende de um Client ID e do consentimento do usuário.

## Eventos

O observador acompanha mudanças de propriedades e de proprietários MPRIS no D-Bus e publica:

- `media.track.changed`
- `media.playback.started`
- `media.playback.paused`
- `media.playback.resumed`
- `media.playback.stopped`
- `media.player.appeared`
- `media.player.disappeared`

Referências:

- https://specifications.freedesktop.org/mpris-spec/latest/
- https://github.com/altdesktop/playerctl
- https://lrclib.net/
- https://developer.spotify.com/documentation/web-api/
- https://developer.spotify.com/documentation/web-api/concepts/scopes
