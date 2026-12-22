# Exemplos de controle remoto

O controle remoto global permanece desabilitado. Estes comandos iniciam uma instância própria com `allow_remote_control socket-only` e um socket Unix em `$XDG_RUNTIME_DIR/rice-terminal/`.

```bash
# Iniciar e consultar
rice-terminal remote start --instance automation
rice-terminal remote status
rice-terminal remote ls --instance automation
rice-terminal remote processes --instance automation

# Criar abas, splits e janelas
rice-terminal remote tab --instance automation --title "Logs"
rice-terminal remote split --instance automation --title "Testes"
rice-terminal remote split --instance automation --horizontal
rice-terminal remote window --instance automation --title "Outra janela"

# Executar comandos e enviar texto
rice-terminal remote run --instance automation git status
rice-terminal remote send --instance automation --match 'id:1' $'echo olá\n'

# Títulos e conteúdo
rice-terminal remote title --instance automation "Servidor" --match 'id:1'
rice-terminal remote title --instance automation "Servidor" --match 'title:Split remoto'
rice-terminal remote tab-title --instance automation "Projeto" --match 'id:1'
rice-terminal remote text --instance automation --match 'id:1'
rice-terminal remote layout --instance automation splits

# Salvar a disposição como sessão
rice-terminal session save "$HOME/minha-sessao.kitty-session" --instance automation

# Encerrar e limpar sockets obsoletos
rice-terminal remote stop --instance automation
rice-terminal remote cleanup
```

O wrapper `scripts/automation/kitty-rc.sh` recebe os mesmos argumentos de `rice-terminal remote`.

O Kitty separa as expressões de `--match` por espaços. Quando o valor contém espaços, como `title:Split remoto`, o wrapper coloca esse valor entre aspas antes de enviá-lo ao Kitty: `title:"Split remoto"`. Expressões que já contêm aspas são enviadas como foram informadas. Expressões combinadas com `and`, `or` e `not` mantêm esses operadores.

Endereços `tcp:` são recusados. Os comandos que alteram cores, opacidade, fonte, espaçamento, ligaduras e imagens de fundo são recusados por `rice-terminal remote call`.
