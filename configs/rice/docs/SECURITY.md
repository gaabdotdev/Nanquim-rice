# Segurança

## Ameaças consideradas

- Sobrescrita de configurações do usuário durante o deployment.
- Links simbólicos usados para alcançar arquivos fora dos diretórios permitidos.
- Exposição de senhas de Wi-Fi, tokens do Spotify e conteúdo de chaves privadas.
- Conteúdo sensível guardado no histórico da área de transferência.
- Serviços expostos na rede.
- Sockets acessíveis por outros usuários.
- Alterações acidentais em rede, energia, firewall, SSH e associações de aplicativos.

## Controles

### Deployment

- As origens precisam estar dentro do repositório.
- Os destinos precisam estar em `~/.config`, nos diretórios XDG de dados, estado e cache, ou em `~/.local/bin`.
- Destinos em `/etc` e em diretórios do sistema são recusados.
- O diretório pai do destino é resolvido para impedir que um link simbólico leve a escrita para fora dos diretórios permitidos.
- Arquivos existentes que não pertencem ao RICE geram conflito. A substituição exige `--replace-conflicts` e confirmação, e salva backup.
- Arquivos modificados externamente são preservados na restauração, salvo com `--force`, que também faz backup.
- O manifesto registra origem, destino, método e checksums.

### Credenciais

- A conexão Wi-Fi usa `nmcli --ask`. Não existe opção de senha na linha de comando.
- Os logs e a saída passam por redação de tokens, senhas, cabeçalhos de autorização e códigos OAuth em parâmetros de URL.
- O Spotify usa OAuth Authorization Code com PKCE, sem Client Secret. Os tokens ficam no Secret Service, fornecido pelo gnome-keyring. Eles não são gravados em arquivos do repositório nem exibidos.
- A auditoria de SSH lista nomes e permissões dos arquivos de `~/.ssh` e não lê o conteúdo das chaves privadas.
- O `.gitignore` exclui arquivos `.env`, `token.json`, `tokens.json`, `credentials.json`, `*.secret` e configurações locais de mídia e área de transferência.

### Permissões

- `~/.local/state/rice` e `/run/user/1000/rice` têm permissão 0700.
- O arquivo de eventos tem permissão 0600.
- O socket de eventos tem permissão 0600.
- O cache de capas tem permissão 0700.
- O cache de letras grava arquivos com permissão 0600.
- O controle remoto do Kitty usa somente sockets Unix em instâncias iniciadas explicitamente. O controle remoto global permanece desabilitado.

### Operações que exigem confirmação

- Substituição de arquivos em conflito.
- Restauração e remoção do deployment.
- Instalação de pacotes com `sudo`.
- Alteração de perfil de energia.
- Alteração de perfis de rede, IP estático e DNS.
- Desconexão e exclusão de perfis Wi-Fi, e desativação do Wi-Fi.
- Limpeza do histórico da área de transferência.
- Alteração de associações MIME e do terminal padrão.
- Remoção de dispositivo Bluetooth e desligamento do adaptador.
- Inicialização de servidor iPerf3.

### Operações somente leitura

- A auditoria de segurança não altera firewall, SSH nem serviços.
- O diagnóstico de armazenamento não executa testes SMART de escrita.
- Nenhum servidor iPerf3 é iniciado permanentemente.
- O conteúdo da área de transferência não é enviado a serviços externos.
- Os dados de diagnóstico não são enviados a serviços externos. As consultas externas ocorrem somente quando solicitadas: letras pelo LRCLIB, endereço público, benchmarks de internet e Spotify Web API após autorização.

## Observações da auditoria

- Nenhum serviço de firewall está ativo.
- Há portas TCP escutando em todas as interfaces, entre elas 22, 3000, 3306, 5432 e 6379.
- O servidor SSH está ativo.
- `~/.cache/cliphist/db` tem modo 0644. O diretório `~/.cache/cliphist` tem modo 0700.
- Um observador externo de `wl-paste`, PID 3616, não obedece à pausa do histórico do RICE.

Esses itens aparecem como recomendações em `rice security audit`. Nenhuma alteração foi aplicada.
