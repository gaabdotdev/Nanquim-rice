# Efeitos opcionais do Kitty

Nenhum efeito desta pasta é carregado pela configuração principal.

O Kitty instalado é o 0.41.1. A documentação dessa versão descreve `cursor_trail`, o rastro do cursor, e não oferece uma opção para carregar shaders de pós-processamento definidos pelo usuário.

| Efeito pedido | Situação no Kitty 0.41.1 | Uso |
|---|---|---|
| Cursor Trails | Disponível por `cursor_trail` | `rice-terminal shader cursor-trail` |
| Inside the Matrix | Não há opção de shader de pós-processamento nesta versão | Indisponível |
| Northern Lights | Não há opção de shader de pós-processamento nesta versão | Indisponível no Kitty. O CAVA instalado possui `shaders/northern_lights.frag` para a saída `sdl_glsl`, que não é usada pela configuração do terminal |
| Spotlight | Não há opção de shader de pós-processamento nesta versão | Indisponível |
| Pond Ripple | Não há opção de shader de pós-processamento nesta versão | Indisponível |

`rice-terminal shader cursor-trail` abre uma janela separada do Kitty com `shaders/cursor-trail.conf`. A configuração das janelas normais continua sem o rastro.

`rice-terminal shader list` mostra esta disponibilidade.
