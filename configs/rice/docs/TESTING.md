# Testes

## Execução

```bash
cd ~/Documentos/gitHub/RICE
python3 -m unittest discover -s tests -t . -v
```

Resultado da última execução: 111 testes, todos aprovados, código de saída 0.

## Organização

| Arquivo | Cobertura |
|---|---|
| `tests/unit/test_cli.py` | ajuda, versão, comando desconhecido, JSON, opções globais, timeout, caminhos com espaços |
| `tests/unit/test_modules.py` | manifestos, aliases, origens de deployment, pontos de entrada, YAML, perfis, READMEs e testes declarados |
| `tests/unit/test_events.py` | validação, JSONL, duplicação, socket Unix e mapeamento de eventos do Hyprland |
| `tests/unit/test_deployment.py` | dry-run, conflito, confirmação, backup, idempotência, restauração, alteração externa, link quebrado, diretórios criados, link do comando, instalação de módulos sem arquivos de deployment e módulo desconhecido |
| `tests/unit/test_hyprland_config.py` | validação pelo Hyprland, atalhos obrigatórios, atalhos reservados, ausência de opções visuais e monitores |
| `tests/unit/test_module_commands.py` | contexto, área de transferência, capturas, aplicativos padrão, energia, rede, notificações e benchmark local |
| `tests/unit/test_network_parsers.py` | ping, LibreSpeed, Ookla, iPerf3, histórico e configuração de IP em dry-run |
| `tests/unit/test_media.py` | correspondência de letras, LRC, nomes MPRIS e estado do Spotify |
| `tests/unit/test_clipboard.py` | estado, histórico desativado, prévia oculta e confirmação de limpeza |
| `tests/unit/test_screenshots.py` | geometria, dry-run da gravação, arquivo ausente e vídeo inválido |
| `tests/unit/test_context.py` | perfis, ativação, consulta e retorno ao perfil anterior |
| `tests/unit/test_application_defaults.py` | categorias, consulta MIME, entrada inválida e terminal padrão |
| `tests/security/test_security.py` | redação, caminhos, links, entradas inválidas, senha Wi-Fi, arquivos de token e permissões |
| `tests/integration/test_live_readonly.py` | IPC do Hyprland, NetworkManager, Ethernet, MPRIS, systemd, D-Bus, portais, XDG, Kitty, saúde, segurança e doctor |

Os testes unitários usam diretórios pessoais e XDG temporários. Os testes de integração consultam a sessão atual sem alterar conexões, perfis de energia, firewall ou configurações.

## Verificações operacionais executadas

| Verificação | Resultado |
|---|---|
| `Hyprland --verify-config -c modules/hyprland/config/hyprland.lua` | `config ok` |
| Configuração do Hyprland instalada em diretório temporário | `config ok` |
| Deployment temporário com conflito | código 5, arquivo original preservado |
| Deployment temporário com `--replace-conflicts --yes` | 37 links instalados |
| Segunda instalação temporária | 37 itens inalterados |
| Verificação após substituição externa e link quebrado | WARNING para o arquivo substituído, ERROR para o link quebrado, código 1 |
| Restauração sem `--force` | código 5, arquivo externo preservado, um único backup de segurança |
| Restauração com `--force` | arquivo original de `hyprland.lua` restaurado com o checksum original |
| Captura de tela completa e de monitor | PNG 1920x1080 |
| Captura da janela ativa | PNG 1878x1038 |
| Captura em caminho com espaço | arquivo criado |
| Gravação com `rice screenshots record start` e `stop`, em caminho com espaços e acentos | MP4 H.264 1920x1080, 287 quadros, 3,8124 s, decodificado pelo ffmpeg sem erro |
| Observador de eventos por 5 segundos | Hyprland conectado, fontes D-Bus inscritas, udev ativo, 6 eventos |
| `rice install` em dry-run para network, health, power, security, devices, context-manager e application-defaults | código 0; os módulos sem arquivos de deployment informam que nenhum arquivo precisa ser instalado e listam pacotes opcionais ausentes |
| `rice install terminal --dry-run` | código 0; 38 alterações previstas; o plano não inclui arquivos de `__pycache__` nem `.pyc` |
| Perfis de rede antes e depois dos testes | inalterados |
| Perfil de energia depois dos testes | `performance` |

## Não testado

- Logout e login.
- Suspensão e retomada, indisponíveis porque a suspensão está mascarada.
- Bloqueio real da sessão, para não bloquear a sessão em uso.
- Pressionamento físico dos atalhos da configuração do repositório, que não está aplicada à sessão.
- Seleção interativa de região pelo slurp.
- Conexão Wi-Fi, porque não há interface Wi-Fi.
- Pareamento Bluetooth, porque não há adaptador e o serviço está inativo.
- Benchmarks reais de internet e de rede local, porque as ferramentas não estão instaladas.
- Login OAuth do Spotify.
- Troca de monitor, porque há um monitor.
- Instalação na configuração ativa.
