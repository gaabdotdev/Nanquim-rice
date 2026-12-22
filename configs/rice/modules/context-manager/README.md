# Módulo context-manager

Perfis operacionais ativados manualmente.

| Perfil | Arquivo | Sessão do Kitty |
|---|---|---|
| General | `config/general.yaml` | general |
| Development | `config/development.yaml` | development |
| AI Lab | `config/ai-lab.yaml` | ai-lab |
| Homelab | `config/homelab.yaml` | homelab |
| Media | `config/media.yaml` | — |
| Presentation | `config/presentation.yaml` | — |
| Battery Saver | `config/battery-saver.yaml` | — |

```bash
rice context list
rice context status
rice context show development
rice context activate development
rice context activate development --open-session
rice context activate presentation --apply-settings
rice context activate ai-lab
rice context activate homelab
rice context previous
```

A ativação registra o perfil atual e o anterior em `$XDG_STATE_HOME/rice/context/state.json` e publica o evento `context.changed`. Ativar o perfil que já está ativo não repete ações.

A ativação não encerra aplicativos. A sessão do Kitty só é aberta com `--open-session`, e não é aberta de novo se a janela dessa sessão já existir.

O modo não perturbe e o perfil de energia sugeridos só são aplicados com `--apply-settings`. A mudança do perfil de energia pede confirmação e guarda o perfil anterior para restauração.
