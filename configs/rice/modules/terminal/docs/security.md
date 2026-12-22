# Segurança do controle remoto

## Configuração global

A configuração funcional instalada em `~/.config/kitty/rice/` não define `allow_remote_control` nem `listen_on`.

Na configuração ativa observada, o analisador do Kitty informa `allow_remote_control = no` e `listen_on = none`. O padrão do Kitty 0.41.1 para `allow_remote_control` é `no`.

## Perfil separado

As instâncias que precisam de automação carregam `~/.config/kitty/rice/profiles/remote-control.conf`, que define:

```conf
allow_remote_control socket-only
```

Segundo a definição dessa opção no Kitty 0.41.1, `socket-only` aceita sem confirmação os pedidos recebidos por um socket e recusa os pedidos recebidos pelo dispositivo de terminal.

O teste executado dentro de uma instância com esse perfil, sem a variável `KITTY_LISTEN_ON`, retornou:

```text
Error: Remote control is allowed over a socket only
```

## Socket Unix

- Os sockets ficam em `$XDG_RUNTIME_DIR/rice-terminal/`.
- `$XDG_RUNTIME_DIR` observado: `/run/user/1000`, pertencente ao usuário, com permissão `700`.
- O diretório `rice-terminal` é criado com permissão `700`.
- O diretório é recusado se for um link simbólico ou pertencer a outro usuário.
- Os scripts ajustam cada socket criado para a permissão `600`.
- Nomes de instância aceitam apenas letras, números, ponto, sublinhado e hífen, com até 49 caracteres.
- Endereços iniciados por `tcp:` são recusados pelos comandos de automação.

Os painéis usam `listen_on` por `--override`. Nesse caso, o Kitty acrescenta o PID ao nome do socket, por exemplo `panel-cava.sock-630243`. O módulo registra o caminho criado e aceita esse sufixo somente dentro do diretório gerenciado.

## Sockets obsoletos

`rice-terminal remote cleanup` percorre os sockets do diretório gerenciado. Um socket é removido somente quando:

- está dentro de `$XDG_RUNTIME_DIR/rice-terminal/`;
- é um socket Unix e não é um link simbólico;
- pertence ao usuário atual;
- não responde a `kitten @ ls`.

Sockets que respondem são mantidos.

## Riscos

O controle remoto permite ler o conteúdo das janelas, enviar texto, executar programas e fechar janelas.

Com `socket-only`, qualquer processo do mesmo usuário que consiga acessar o socket pode enviar comandos. As permissões impedem o acesso de outros usuários, mas não separam processos do próprio usuário.

Os processos iniciados dentro da instância recebem a variável `KITTY_LISTEN_ON`, que indica o socket. No teste, `kitten @ ls` executado dentro da instância com essa variável conseguiu consultar a instância pelo socket. Programas executados nessas instâncias devem ser considerados capazes de controlá-las.

Por isso, o controle remoto fica limitado às instâncias iniciadas explicitamente para automação, painéis e acesso rápido. As janelas comuns do Kitty continuam com o controle remoto desabilitado.

Comandos remotos que alteram a aparência são recusados por `rice-terminal remote call`: `set-colors`, `set-background-opacity`, `set-font-size`, `set-spacing`, `disable-ligatures`, `set-background-image`, `set-window-logo`, `set-tab-color` e `load-config`.

Um processo com acesso ao socket ainda pode chamar `kitten @` diretamente. A restrição do wrapper vale para as chamadas feitas por meio dele.

## Referência

https://sw.kovidgoyal.net/kitty/remote-control/
