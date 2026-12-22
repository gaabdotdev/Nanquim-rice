# RICE

Infraestrutura operacional do desktop Debian com Hyprland e Kitty. O comando `rice` centraliza o diagnóstico, o deployment das configurações e os módulos do ambiente.

Esta etapa trata de infraestrutura, configurações e automação. A camada visual será construída depois.

## Uso

```bash
cd ~/Documentos/gitHub/RICE
./rice --help
./rice status
./rice doctor
./rice modules list
./rice install --dry-run
```

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `rice` | executável da CLI |
| `core/rice_core/` | CLI, deployment, backup, diagnóstico, eventos, IPC, estado, logs e segurança |
| `modules/` | 14 módulos, cada um com `module.yaml` e `README.md` |
| `systemd/user/` | unidades de usuário do observador de eventos e do hypridle |
| `shared/libraries/` | biblioteca comum dos módulos |
| `tests/` | testes unitários, de integração e de segurança |
| `docs/` | documentação |

## Módulos

`terminal`, `hyprland`, `system-services`, `network`, `media`, `system-health`, `power`, `security`, `clipboard`, `screenshots`, `devices`, `notifications`, `context-manager` e `application-defaults`.

## Documentação

- [Auditoria](docs/AUDIT-REPORT.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Instalação](docs/INSTALLATION.md)
- [Configuração](docs/CONFIGURATION.md)
- [Segurança](docs/SECURITY.md)
- [Rede](docs/NETWORK.md)
- [Mídia](docs/MEDIA.md)
- [Energia](docs/POWER.md)
- [Saúde do sistema](docs/SYSTEM-HEALTH.md)
- [Automação e eventos](docs/AUTOMATION.md)
- [Solução de problemas](docs/TROUBLESHOOTING.md)
- [Testes](docs/TESTING.md)
- [Roteiro](docs/ROADMAP.md)
- [Relatório de implementação](IMPLEMENTATION-REPORT.md)

## Testes

```bash
python3 -m unittest discover -s tests -t .
```

## Licença

Nenhuma licença foi definida para este repositório.
