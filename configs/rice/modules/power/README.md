# Módulo power

Gerenciamento de energia pelo `power-profiles-daemon`, que está instalado e ativo. TLP, tuned e auto-cpufreq não estão instalados. Nenhum gerenciador é removido.

Os perfis ficam em `config/profiles.yaml`:

| Perfil do RICE | Perfil do power-profiles-daemon |
|---|---|
| battery-saver | power-saver |
| balanced | balanced |
| performance | performance |

```bash
rice power status
rice power profiles
rice power set balanced
rice power set battery-saver
rice power set performance
rice power previous
rice power battery
rice power doctor
rice power suspend-status
```

A mudança de perfil exige confirmação e registra o perfil anterior, que pode ser restaurado com `rice power previous`.

Este computador não tem bateria. A suspensão está mascarada e bloqueada pelo inibidor do homelab. O módulo não altera essas políticas.

Referência: https://linrunner.de/tlp/
