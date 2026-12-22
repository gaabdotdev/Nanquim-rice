"""Serviços da sessão: D-Bus, polkit, áudio, portais, bloqueio e inatividade."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

from rice_core import paths  # noqa: E402
from rice_module import (  # noqa: E402
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    command_exists,
    doctor_item,
    failed,
    run,
    service_state,
)

MODULE = "system-services"


def register(sub) -> None:
    services = sub.add_parser("services", help="serviços da sessão do desktop")
    actions = services.add_subparsers(dest="action")
    actions.add_parser("status")
    actions.add_parser("dbus")
    actions.add_parser("polkit")
    actions.add_parser("portals")
    actions.add_parser("audio")
    actions.add_parser("lock")
    actions.add_parser("idle")

    audio = sub.add_parser("audio", help="estado e controle do áudio PipeWire")
    audio_actions = audio.add_subparsers(dest="action")
    audio_actions.add_parser("status")
    volume = audio_actions.add_parser("volume")
    volume.add_argument("value", nargs="?", help="percentual, por exemplo 40%%, ou ajuste +5%% / -5%%")
    volume.add_argument("--source", action="store_true", help="aplica ao microfone padrão")
    mute = audio_actions.add_parser("mute")
    mute.add_argument("state", nargs="?", choices=["on", "off", "toggle"], default="toggle")
    mute.add_argument("--source", action="store_true")
    default = audio_actions.add_parser("set-default")
    default.add_argument("id", help="identificador listado por rice audio status")


def user_units() -> dict[str, str]:
    units = [
        "pipewire.service", "pipewire-pulse.service", "wireplumber.service", "pulseaudio.service",
        "xdg-desktop-portal.service", "xdg-desktop-portal-hyprland.service", "xdg-desktop-portal-gtk.service",
        "hyprpolkitagent.service", "hypridle.service", "rice-hypridle.service", "rice-events.service",
        "gnome-keyring-daemon.service",
    ]
    return {unit: service_state(unit, user=True) for unit in units}


def polkit_agents() -> list[str]:
    result = run(["ps", "-eo", "pid=,args="], timeout=5)
    agents = []
    for line in result.stdout.splitlines():
        if re.search(r"polkit.*(agent|authentication)|hyprpolkitagent|polkit-gnome|lxpolkit|mate-polkit", line) and "polkitd" not in line:
            agents.append(line.strip())
    return agents


def dbus_names() -> list[str]:
    result = run(["busctl", "--user", "list", "--no-pager", "--no-legend"], timeout=10)
    return [line.split()[0] for line in result.stdout.splitlines() if line.strip()]


def audio_status(ctx) -> dict:
    data: dict = {
        "services": {
            "pipewire": service_state("pipewire.service", user=True),
            "pipewire-pulse": service_state("pipewire-pulse.service", user=True),
            "wireplumber": service_state("wireplumber.service", user=True),
            "pulseaudio": service_state("pulseaudio.service", user=True),
        }
    }
    if command_exists("pactl"):
        info = run(["pactl", "info"], timeout=ctx.timeout)
        for line in info.stdout.splitlines():
            key, _, value = line.partition(":")
            if key.strip() in {"Server Name", "Default Sink", "Default Source"}:
                data[key.strip().lower().replace(" ", "_")] = value.strip()
    if command_exists("wpctl"):
        status = run(["wpctl", "status"], timeout=ctx.timeout)
        data["sinks"], data["sources"] = parse_wpctl(status.stdout)
    return data


def parse_wpctl(text: str) -> tuple[list[dict], list[dict]]:
    sinks, sources = [], []
    section = None
    audio = False
    for raw in text.splitlines():
        line = raw.replace("│", " ").replace("├─", " ").replace("└─", " ").strip()
        if line == "Audio":
            audio = True
            continue
        if line in {"Video", "Settings"}:
            audio = False
        if not audio:
            continue
        if line.startswith("Sinks:"):
            section = sinks
            continue
        if line.startswith("Sources:"):
            section = sources
            continue
        if line.endswith(":") and not re.match(r"^\*?\s*\d+\.", line):
            section = None
            continue
        match = re.match(r"^(\*)?\s*(\d+)\.\s+(.+?)(?:\s+\[vol:\s*([0-9.]+)(\s+MUTED)?\])?$", line)
        if match and section is not None:
            section.append({
                "id": int(match.group(2)),
                "name": match.group(3).strip(),
                "default": bool(match.group(1)),
                "volume": float(match.group(4)) if match.group(4) else None,
                "muted": bool(match.group(5)),
            })
    return sinks, sources


def portal_status() -> dict:
    names = dbus_names()
    config = paths.config_home() / "xdg-desktop-portal" / "hyprland-portals.conf"
    system_config = Path("/usr/share/xdg-desktop-portal/hyprland-portals.conf")
    return {
        "xdg-desktop-portal": service_state("xdg-desktop-portal.service", user=True),
        "xdg-desktop-portal-hyprland": service_state("xdg-desktop-portal-hyprland.service", user=True),
        "xdg-desktop-portal-gtk": service_state("xdg-desktop-portal-gtk.service", user=True),
        "dbus_interfaces": [name for name in names if "portal" in name],
        "user_config": str(config) if config.exists() else None,
        "system_config": system_config.read_text().strip() if system_config.exists() else None,
        "backends": sorted(p.name for p in Path("/usr/share/xdg-desktop-portal/portals").glob("*.portal")),
    }


def lock_status() -> dict:
    return {
        "hyprlock": command_exists("hyprlock"),
        "swaylock": command_exists("swaylock"),
        "selected": "hyprlock" if command_exists("hyprlock") else ("swaylock" if command_exists("swaylock") else None),
        "running": [
            name for name in ("hyprlock", "swaylock")
            if run(["pidof", name], timeout=3).returncode == 0
        ],
        "hypridle_installed": command_exists("hypridle"),
        "hypridle_service": service_state("hypridle.service", user=True),
        "rice_hypridle_service": service_state("rice-hypridle.service", user=True),
        "suspend_target": run(["systemctl", "is-enabled", "suspend.target"], timeout=5).stdout.strip(),
        "sleep_inhibitors": [
            line.strip() for line in run(["systemd-inhibit", "--list", "--no-pager", "--no-legend"], timeout=5).stdout.splitlines()
            if "sleep" in line
        ],
    }


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    if args.command == "audio":
        return audio_command(action, args, ctx)

    if action == "status":
        return Result(EXIT_OK, {
            "user_services": user_units(),
            "dbus_session": bool(__import__("os").environ.get("DBUS_SESSION_BUS_ADDRESS")),
            "polkit_agents": polkit_agents(),
            "lock": lock_status(),
        })
    if action == "dbus":
        names = dbus_names()
        return Result(EXIT_OK, {
            "session_bus": __import__("os").environ.get("DBUS_SESSION_BUS_ADDRESS"),
            "system_bus": service_state("dbus.service"),
            "names": len(names),
            "portals": [name for name in names if "portal" in name.lower()],
            "mpris": [name for name in names if name.startswith("org.mpris.")],
            "notifications": "org.freedesktop.Notifications" in names,
            "secret_service": "org.freedesktop.secrets" in names,
        })
    if action == "polkit":
        agents = polkit_agents()
        return Result(EXIT_OK, {
            "polkitd": service_state("polkit.service"),
            "hyprpolkitagent_service": service_state("hyprpolkitagent.service", user=True),
            "agents": agents,
            "agent_count": len(agents),
        })
    if action == "portals":
        return Result(EXIT_OK, portal_status())
    if action == "audio":
        return Result(EXIT_OK, audio_status(ctx))
    if action in {"lock", "idle"}:
        return Result(EXIT_OK, lock_status())
    return Result(EXIT_USAGE, message="Ação desconhecida.")


def audio_command(action: str, args, ctx) -> Result:
    if not command_exists("wpctl"):
        return Result(EXIT_UNAVAILABLE, message="wpctl não está disponível.")
    if action == "status":
        return Result(EXIT_OK, audio_status(ctx))
    target = "@DEFAULT_AUDIO_SOURCE@" if getattr(args, "source", False) else "@DEFAULT_AUDIO_SINK@"
    if action == "volume":
        if args.value is None:
            result = run(["wpctl", "get-volume", target], timeout=ctx.timeout)
            if not result.ok:
                return failed(result, "Não foi possível consultar o volume")
            return Result(EXIT_OK, {"target": target, "volume": result.stdout.strip()})
        if not re.fullmatch(r"[+-]?\d{1,3}(\.\d+)?%?", args.value):
            return Result(EXIT_USAGE, message="Volume inválido. Use 40%, +5% ou -5%.")
        value = args.value if args.value.endswith("%") else args.value + "%"
        if ctx.dry_run:
            return Result(EXIT_OK, message=f"Dry-run: wpctl set-volume {target} {value}")
        argv = ["wpctl", "set-volume"]
        if not value.startswith("-"):
            argv += ["-l", "1"]
        argv += [target, value]
        result = run(argv, timeout=ctx.timeout)
        if not result.ok:
            return failed(result, "Não foi possível alterar o volume")
        current = run(["wpctl", "get-volume", target], timeout=ctx.timeout).stdout.strip()
        return Result(EXIT_OK, {"target": target, "volume": current})
    if action == "mute":
        value = {"on": "1", "off": "0", "toggle": "toggle"}[args.state]
        if ctx.dry_run:
            return Result(EXIT_OK, message=f"Dry-run: wpctl set-mute {target} {value}")
        result = run(["wpctl", "set-mute", target, value], timeout=ctx.timeout)
        if not result.ok:
            return failed(result, "Não foi possível alterar o mudo")
        return Result(EXIT_OK, {"target": target, "volume": run(["wpctl", "get-volume", target]).stdout.strip()})
    if action == "set-default":
        if not args.id.isdigit():
            return Result(EXIT_USAGE, message="O identificador precisa ser numérico.")
        if ctx.dry_run:
            return Result(EXIT_OK, message=f"Dry-run: wpctl set-default {args.id}")
        result = run(["wpctl", "set-default", args.id], timeout=ctx.timeout)
        if not result.ok:
            return failed(result, "Não foi possível definir o dispositivo padrão")
        return Result(EXIT_OK, message=f"Dispositivo padrão definido: {args.id}")
    return Result(EXIT_USAGE, message="Use rice audio --help.")


def checks(ctx) -> list[dict]:
    items = []
    units = user_units()
    for unit in ("pipewire.service", "wireplumber.service", "pipewire-pulse.service"):
        items.append(doctor_item(MODULE, f"Áudio {unit}", "OK" if units[unit] == "active" else "ERROR", units[unit]))
    if units["pulseaudio.service"] == "active":
        items.append(doctor_item(MODULE, "PulseAudio", "WARNING", "pulseaudio.service ativo junto com o PipeWire"))
    else:
        items.append(doctor_item(MODULE, "Compatibilidade PulseAudio", "OK", "fornecida por pipewire-pulse; pulseaudio.service " + units["pulseaudio.service"]))

    for unit in ("xdg-desktop-portal.service", "xdg-desktop-portal-hyprland.service", "xdg-desktop-portal-gtk.service"):
        items.append(doctor_item(MODULE, f"Portal {unit}", "OK" if units[unit] == "active" else "WARNING", units[unit]))

    agents = polkit_agents()
    if len(agents) == 1:
        items.append(doctor_item(MODULE, "Agente Polkit", "OK", agents[0]))
    elif not agents:
        items.append(doctor_item(MODULE, "Agente Polkit", "ERROR", "nenhum agente de autenticação em execução"))
    else:
        items.append(doctor_item(MODULE, "Agente Polkit", "WARNING", f"{len(agents)} agentes em execução: " + "; ".join(agents)))

    lock = lock_status()
    if lock["selected"]:
        status = "OK" if lock["selected"] == "hyprlock" else "WARNING"
        items.append(doctor_item(MODULE, "Bloqueio de sessão", status, f"bloqueador disponível: {lock['selected']}" + ("" if lock["hyprlock"] else "; hyprlock não instalado")))
    else:
        items.append(doctor_item(MODULE, "Bloqueio de sessão", "ERROR", "nenhum bloqueador disponível"))
    items.append(doctor_item(MODULE, "hypridle", "OK" if lock["hypridle_installed"] else "NOT_AVAILABLE",
                             f"instalado; serviço {lock['hypridle_service']}; suspensão {lock['suspend_target']}" if lock["hypridle_installed"] else "não instalado"))
    names = dbus_names()
    items.append(doctor_item(MODULE, "D-Bus da sessão", "OK" if names else "ERROR", f"{len(names)} nomes registrados" if names else "sem resposta"))
    return items
