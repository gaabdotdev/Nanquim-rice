# Watchexec

O Watchexec observa arquivos e executa um comando quando eles mudam. Nenhum observador é iniciado automaticamente pelo RICE.

Exemplos para executar dentro do diretório de um projeto:

```bash
# Executa os testes quando arquivos Python mudam.
watchexec --restart --exts py -- python -m pytest

# Executa uma receita do just ao salvar.
watchexec --restart --exts py,js,ts,rs,go -- just test

# Valida arquivos de configuração ao salvar.
watchexec --restart --exts toml,json,yaml -- just check
```

Limite a observação ao diretório do projeto. Evite observar o diretório pessoal inteiro.

Opções úteis:

- `--restart`: encerra a execução anterior quando há uma nova alteração.
- `--exts`: limita os tipos de arquivo observados.
- `--ignore`: exclui caminhos, por exemplo `--ignore 'target/**'`.
- `--debounce 500ms`: agrupa alterações próximas.

A receita `watch-test` em `modules/terminal/templates/just/justfile` usa o Watchexec somente quando chamada.
