# Tipografia

## Fontes comparadas

| Fonte | Situação | Observação na captura |
|---|---|---|
| IosevkaTerm Nerd Font | Instalada em `~/.local/share/fonts/IosevkaTermNerdFont/` a partir do Nerd Fonts 3.5.1 | Zero cortado. `I`, `l` e `1` distinguíveis. Ícones legíveis |
| IosevkaTerm Nerd Font Mono | Instalada junto com o mesmo pacote | Ícones menores que na variante IosevkaTerm Nerd Font |
| JetBrainsMono Nerd Font | Já instalada e usada pela configuração anterior | Zero pontuado. Ícones maiores e legíveis |
| Iosevka Nerd Font | Já instalada | A captura ficou em branco e não permitiu comparação |

As capturas estão em `docs/screenshots/font-iosevkaterm.png` e `docs/screenshots/font-jetbrains.png`.

## Escolha

Fonte principal: **IosevkaTerm Nerd Font**, tamanho **15.0**.

A escolha segue a preferência inicial. A variante Term mantém largura adequada ao terminal, o zero cortado diferencia o algarismo da letra O, e os glifos do Nerd Font apareceram na captura.

Alternativa: **JetBrainsMono Nerd Font**, já instalada. Para usá-la, altere `font_family` em `kitty/deep-atlantic/modules/typography.conf`.

Configuração efetiva confirmada pelo carregador do Kitty 0.41.1:

```text
font_family = IosevkaTerm Nerd Font
font_size = 15.0
disable_ligatures = always
```

`modify_font cell_height 108%` aumenta o espaçamento vertical.

## Ligaduras

As ligaduras estão desativadas com `disable_ligatures always`, para que operadores como `!=`, `==` e `=>` mantenham os caracteres digitados.

## Instalação da fonte

- Origem: arquivo `IosevkaTerm.tar.xz` do Nerd Fonts 3.5.1.
- SHA-256 do arquivo: `054a4a369cdcc5d57e9bc91ea56dfefd66c71c253dcb0c0d7b72c0810373da26`.
- A comparação com `nerd-fonts-SHA-256.txt` retornou `SUCESSO`.
- Destino: `~/.local/share/fonts/IosevkaTermNerdFont/`.
- Licença: SIL Open Font License 1.1, presente em `~/.local/share/fonts/IosevkaTermNerdFont/LICENSE.md`.
- Nenhum arquivo de fonte está rastreado pelo Git.
- As outras fontes do sistema não foram alteradas.

## Ícones

A listagem do eza na captura `deep-atlantic-tabs.png` mostra ícones de diretório e de arquivo. O prompt mostra o ícone de branch `󰊢`.
