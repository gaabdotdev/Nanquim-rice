# Gaab Homelab Bootstrap

Reproducible **Debian 13** provisioning layer for a personal homelab.

The desktop rice is called **Nanquim**. `gaab-homelab` remains the name of this bootstrap repository.

This is **not** a Linux distribution and **not** an ISO (yet). It configures a
clean Debian 13 install into a predictable workstation/server baseline.

```bash
git clone <REPOSITORY> gaab-homelab
cd gaab-homelab
sudo ./install.sh
```

## What v1 installs

| Area | Behaviour |
|------|-----------|
| System | apt, timezone, locale, hostname, NTP |
| Packages | admin/network essentials only |
| Git | installed; identity only if set in YAML |
| Shell | zsh + tmux/fzf/rg/fd/bat/eza/neovim |
| Python | python3 + venv (no `break-system-packages`) |
| Node | **fnm** + configurable LTS |
| Docker | Engine + Compose plugin |
| SSH | hardened drop-in (`PermitRootLogin no`) |
| Firewall | UFW deny-in / allow-out + SSH |
| Directories | `~/dev`, `~/lab`, `/srv`, `/opt/gaab` |
| Hardware | JSON inventory under `/var/lib/gaab-homelab` |
| Hyprland | optional local GUI (services independent) |
| Panacea | clones [EnsixD/Panacea](https://github.com/EnsixD/Panacea) + hooks stubs |
| Ollama | runtime **only** — **never** pulls models |
| Power | **never** sleep/suspend/hibernate (physical power button still works) |
| Keyboard | **PT-BR ABNT2** (console, greeter, Hyprland/Panacea) |

## Always-on power policy

By default (`power.never_sleep: true`):

- `systemd-logind` ignores lid / suspend / hibernate keys
- `sleep.target` / `suspend.target` / `hibernate.target` are **masked**
- `gaab-never-sleep.service` holds a persistent `systemd-inhibit`
- `hypridle` is not enabled

The machine only powers off via the **physical power button**, power loss, or an
explicit `systemctl poweroff` / shutdown from an admin.

## Keyboard

Default layout is Brazilian ABNT2 (`br` / `abnt2`) via `/etc/default/keyboard`,
`localectl`, and Hyprland/Panacea input overrides after rice install.

Defaults: `config/default.yaml`.

Local overrides (gitignored):

```bash
cp config/default.yaml config/local.yaml
# edit hostname, git identity, profile, toggles…
sudo ./install.sh
```

### Profiles

```bash
sudo ./install.sh --profile minimal   # no desktop / no ollama / no node
sudo ./install.sh --profile desktop   # GUI, no ollama
sudo ./install.sh --profile homelab   # default
sudo ./install.sh --profile full
```

### Important YAML rules

- **No secrets** (tokens, passwords, private keys).
- `ai.models` must stay `[]` — bootstrap will not pull models even if filled.
- `user:` empty → uses `SUDO_USER` (the account that ran `sudo`).

## Idempotency

State markers live in `/var/lib/gaab-homelab/`. Re-running skips completed modules:

```text
[=] module 08-docker already done
```

Force redo:

```bash
sudo ./install.sh --force
```

Existing user dotfiles (e.g. `~/.zshrc`) are **not** overwritten.

## Logs

```text
/var/log/gaab-homelab/install.log          # symlink to latest
/var/log/gaab-homelab/install-*.log        # timestamped
```

## Architecture

```text
install.sh          entry + module orchestration
lib/                logging, apt, state, config loader
scripts/01–15,99    one responsibility each
config/*.yaml       intent
configs/            versioned stubs (hypr, shell, panacea hooks)
```

## Hyprland / Panacea

Hyprland is an **optional admin GUI**. If the graphical session dies:

- Docker, SSH, Ollama, and systemd keep running.

Panacea is installed reproducibly from upstream, then the exact personal rice
snapshot is overlaid from this repository:

- `configs/panacea/` → `~/.config/panacea/` (shell, lock screen with weather
  gauges + media/lyrics, scripts, settings, sounds, assets)
- `configs/hypr/` → `~/.config/hypr/` (Lua config, custom keybindings incl.
  `SUPER + L` lock, autostart, scripts, wallpapers)
- `configs/kitty/active/` → `~/.config/kitty/` (`kitty.conf`, `theme.conf`)
- `configs/rice/modules/terminal/kitty/` → `~/.config/kitty/rice/` (single source)
- `configs/rice/` → `~/.local/share/gaab-homelab/rice/` plus
  `~/.config/rice/` symlinks and `media.local.yaml`

Module `14-panacea.sh` applies the overlay automatically after the upstream
install. Homelab console navbar panels (`SYS`…`TERM`) are **stubs** under
`/opt/gaab/homelab-console/hooks` — no dashboard UI in v1.

## Firewall ↔ Docker

Docker port publishing can bypass UFW. See `docs/firewall-docker.md`.

## Ollama

After bootstrap:

```bash
ollama list          # may be empty
ollama pull <model>  # you choose — never done by install.sh
```

## Limitations (v1)

- Debian **13 only**
- No host databases
- No ISO
- No full Panacea homelab dashboard
- Panacea install may still prompt / need GPU-specific follow-up
- Ollama installer is staged from upstream `install.sh` (downloaded then run — not `curl \| bash` in one pipe)

## License

MIT — see `LICENSE`.
