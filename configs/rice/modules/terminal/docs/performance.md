# Desempenho

Os resultados ficam em `~/.local/state/rice/terminal/benchmarks/`, fora do repositório.

## Comandos

```bash
rice terminal benchmark
rice terminal benchmark --shell
rice terminal benchmark --plugins
rice terminal benchmark --completion
rice terminal doctor --performance
```

Os mesmos comandos existem em `rice-terminal`.

Cada medição usa 10 execuções depois de 2 execuções de aquecimento. Os tempos incluem a criação do processo.

## Baseline

Arquivo: `baseline-20261220-154008.json`, medido às 15:40, antes da aplicação do Deep Atlantic.

| Medição | Mediana |
|---|---|
| Fish interativo | 24,75 ms |
| Fish não interativo | 24,59 ms |
| Bash interativo | 254,05 ms |
| Zsh interativo | 38,97 ms |
| Prompt do Starship | 1,94 ms |
| `fzf --version` | 1,87 ms |
| Consulta do Zoxide | 1,29 ms |
| `rice --help` | 160,52 ms |
| `kitty --debug-config` | 408,28 ms |

`kitty --debug-config` terminou com código 1 em todas as execuções, porque a opção não existe no Kitty 0.41.1. Esse valor não serve para comparação. As medições posteriores usam o carregamento da configuração por `kitty +runpy`.

Atuin, Carapace, mise, Hyperfine, Delta, Watchexec e Just não estavam disponíveis no baseline.

## Resultado final

Arquivo: `benchmark-all-20261220-160627.json`, medido às 16:06.

| Medição | Mediana | Média | p95 |
|---|---:|---:|---:|
| Fish interativo | 45,84 ms | 45,80 ms | 46,13 ms |
| Fish sem configuração do usuário | 3,18 ms | 3,21 ms | 3,31 ms |
| Bash interativo | 248,62 ms | 249,61 ms | 252,05 ms |
| Zsh interativo | 36,58 ms | 36,72 ms | 37,61 ms |
| Kitty: carregamento da configuração | 238,71 ms | 241,43 ms | 246,38 ms |
| Zoxide: navegação para rice | 1,14 ms | 1,15 ms | 1,23 ms |
| `rice --help` | 152,77 ms | 152,51 ms | 154,38 ms |
| `rice-terminal status` | 15,62 ms | 15,85 ms | 16,31 ms |
| `rice terminal status` | 164,68 ms | 164,78 ms | 165,21 ms |
| Starship: geração do prompt | 6,42 ms | 6,37 ms | 6,60 ms |
| Atuin: inicialização do Fish | 30,56 ms | 31,52 ms | 31,94 ms |
| Atuin: versão | 3,03 ms | 3,06 ms | 3,12 ms |
| Mise: versão | 3,95 ms | 3,98 ms | 4,24 ms |
| Mise: ambiente do diretório | 6,54 ms | 6,53 ms | 6,70 ms |
| Zoxide: consulta | 1,26 ms | 1,25 ms | 1,38 ms |
| FZF: versão | 1,77 ms | 1,84 ms | 1,97 ms |
| Delta: versão | 4,01 ms | 4,03 ms | 4,24 ms |
| Carapace: versão | 3,68 ms | 3,80 ms | 4,08 ms |
| Carapace: completion de mise | 15,90 ms | 15,92 ms | 16,36 ms |
| Fish: completion de git | 64,29 ms | 64,51 ms | 66,09 ms |
| Fish: carregamento das completions do RICE | 65,25 ms | 65,10 ms | 65,78 ms |

O Hyperfine mediu `fish -i -c exit` com mediana de 46,27 ms e média de 46,39 ms, em `benchmark-all-20261220-160627.hyperfine.json`.

Todas as execuções dessa medição terminaram com código 0.

## Comparação

| Medição | Baseline | Final | Diferença |
|---|---:|---:|---:|
| Fish interativo | 24,75 ms | 45,84 ms | +21,09 ms |
| Bash interativo | 254,05 ms | 248,62 ms | −5,43 ms |
| Zsh interativo | 38,97 ms | 36,58 ms | −2,39 ms |
| Prompt do Starship | 1,94 ms | 6,42 ms | +4,48 ms |
| Consulta do Zoxide | 1,29 ms | 1,26 ms | −0,03 ms |
| `fzf --version` | 1,87 ms | 1,77 ms | −0,10 ms |
| `rice --help` | 160,52 ms | 152,77 ms | −7,75 ms |

A inicialização do Fish interativo ficou abaixo da referência de 150 ms. Ela aumentou cerca de 21 ms em relação ao baseline.

O carregamento da configuração do Kitty mede o processo que interpreta `kitty.conf`. Não mede a abertura da janela gráfica.

## Custos observados

- A geração da inicialização do Atuin para o Fish levou 30,56 ms na mediana. Esse comando inclui a inicialização do próprio Fish, que sem configuração levou 3,18 ms.
- O Starship passou de 1,94 ms para 6,42 ms. A configuração consulta o estado do Git e os ambientes do projeto. Não há chamada de rede configurada no prompt.
- O mise usa shims e não executa hook a cada prompt.
- O Carapace só é chamado durante a completion dos comandos selecionados.
- As funções dos seletores ficam em `~/.config/fish/functions/` e são carregadas pelo Fish quando chamadas.

A inicialização do Kitty como janela não foi medida separadamente.
