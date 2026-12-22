# Exemplos de sessões

```bash
rice-terminal session list
rice-terminal session general
rice-terminal session development
rice-terminal session homelab
rice-terminal session ai-lab

rice-terminal session development --directory "$HOME/Documentos/gitHub/RICE"
rice-terminal session development --print
```

Arquivos:

| Sessão | Arquivo | Organização |
|---|---|---|
| general | `kitty/sessions/general.conf` | Um terminal |
| development | `kitty/sessions/development.conf` | Shell principal, servidor, logs, Git e testes |
| homelab | `kitty/sessions/homelab.conf` | Abas de monitoramento, Docker, SSH, serviços e rede |
| ai-lab | `kitty/sessions/ai-lab.conf` | Orquestrador, agentes, monitoramento, logs e desenvolvimento |

As sessões não iniciam servidores, contêineres, conexões SSH, orquestradores ou agentes.

## Salvar uma sessão

O Kitty 0.41.1 abre sessões com `kitty --session`. A ação `save_as_session` existe a partir do Kitty 0.43.0.

Nesta versão:

```bash
rice-terminal remote start --instance automation
rice-terminal session save "$HOME/sessao-salva.kitty-session" --instance automation
rice-terminal session "$HOME/sessao-salva.kitty-session"
```

O arquivo salvo registra janelas, abas, títulos, diretórios, layout e comandos obtidos de `kitten @ ls`. A posição exata dos splits não faz parte dessa saída.

A abertura de arquivos pelo diálogo de salvar sessão das versões mais novas pode depender do portal do desktop. Neste sistema estão instalados `xdg-desktop-portal` 1.20.3, `xdg-desktop-portal-gtk` e `xdg-desktop-portal-hyprland`. O comando `rice-terminal session save` grava o caminho informado diretamente e não abre esse diálogo.
