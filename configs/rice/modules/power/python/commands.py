"""Gerenciamento de energia com o power-profiles-daemon."""

from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
from rice_core.state.store import append_jsonl, read_json, write_json  # noqa: E402
from rice_module import (  # noqa: E402
    EXIT_CONFIRMATION,
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    command_exists,
    confirm,
    doctor_item,
    failed,
    package_installed,
    run,
    service_state,
)

MODULE = "power"
PROFILES_FILE = Path(__file__).resolve().parents[1] / "config" / "profiles.yaml"
MANAGERS = {
    "power-profiles-daemon": ("power-profiles-daemon", "power-profiles-daemon.service"),
    "TLP": ("tlp", "tlp.service"),
    "tuned": ("tuned", "tuned.service"),
    "auto-cpufreq": ("auto-cpufreq", "auto-cpufreq.service"),
}


def register(sub) -> None:
    power = sub.add_parser("power", help="energia e perfis")
    actions = power.add_subparsers(dest="action")
    actions.add_parser("status")
    actions.add_parser("profiles")
    set_profile = actions.add_parser("set", help="altera o perfil de energia")
    set_profile.add_argument("profile", choices=["balanced", "battery-saver", "performance"])
    actions.add_parser("battery")
    actions.add_parser("doctor")
    actions.add_parser("previous", help="volta ao perfil anterior")
    suspend = actions.add_parser("suspend-status", help="mostra se a suspensão é permitida")


def profile_map() -> dict:
    return (yaml.safe_load(PROFILES_FILE.read_text(encoding="utf-8")) or {}).get("profiles", {})


def managers() -> dict:
    result = {}
    for name, (package, unit) in MANAGERS.items():
        result[name] = {"installed": package_installed(package), "service": service_state(unit)}
    result["powertop"] = {"installed": package_installed("powertop"), "service": None}
    return result


def available_profiles() -> list[dict]:
    if not command_exists("powerprofilesctl"):
        return []
    result = run(["powerprofilesctl", "list"], timeout=5)
    profiles = []
    current = None
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.endswith(":") and re.fullmatch(r"\*?\s*[A-Za-z0-9_-]+:", stripped):
            current = {"name": stripped.rstrip(":").lstrip("* ").strip(), "active": stripped.startswith("*")}
            profiles.append(current)
        elif current is not None and ":" in stripped:
            key, _, value = stripped.partition(":")
            current[key.strip().lower()] = value.strip()
    return profiles


def active_profile() -> str | None:
    if not command_exists("powerprofilesctl"):
        return None
    result = run(["powerprofilesctl", "get"], timeout=5)
    return result.stdout.strip() if result.ok else None


def battery_info() -> dict:
    devices = []
    if command_exists("upower"):
        for path in run(["upower", "-e"], timeout=5).stdout.split():
            info = run(["upower", "-i", path], timeout=5).stdout
            entry = {"path": path}
            for line in info.splitlines():
                if ":" in line:
                    key, _, value = line.strip().partition(":")
                    if key in {"state", "percentage", "energy", "energy-full", "energy-full-design", "energy-rate", "time to empty", "capacity", "online", "power supply", "native-path"}:
                        entry[key] = value.strip()
            devices.append(entry)
    return {"devices": devices, "battery_present": any("battery" in d["path"] and "DisplayDevice" not in d["path"] for d in devices)}


def suspend_status() -> dict:
    return {
        unit: run(["systemctl", "is-enabled", unit], timeout=5).stdout.strip()
        for unit in ("sleep.target", "suspend.target", "hibernate.target", "hybrid-sleep.target")
    } | {
        "can_suspend": run(["busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "CanSuspend"], timeout=5).stdout.strip(),
        "can_hibernate": run(["busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "CanHibernate"], timeout=5).stdout.strip(),
        "inhibitors": [line.strip() for line in run(["systemd-inhibit", "--list", "--no-pager", "--no-legend"], timeout=5).stdout.splitlines() if line.strip()],
    }


def lid_behavior() -> dict:
    values = {}
    files = [Path("/etc/systemd/logind.conf"), *sorted(Path("/etc/systemd/logind.conf.d").glob("*.conf"))]
    for file in files:
        if not file.is_file():
            continue
        for line in file.read_text(errors="replace").splitlines():
            line = line.strip()
            if line.startswith(("HandleLidSwitch", "HandleLidSwitchExternalPower", "HandleLidSwitchDocked", "IdleAction")):
                key, _, value = line.partition("=")
                values[key] = {"value": value, "file": str(file)}
    return values or {"note": "nenhuma configuração explícita; valem os padrões do systemd-logind"}


def brightness() -> list[dict]:
    rows = []
    base = Path("/sys/class/backlight")
    if base.is_dir():
        for item in base.iterdir():
            current = item / "brightness"
            maximum = item / "max_brightness"
            try:
                rows.append({"device": item.name, "brightness": int(current.read_text()), "max": int(maximum.read_text())})
            except (OSError, ValueError):
                continue
    return rows


def status_data() -> dict:
    return {
        "strategy": "power-profiles-daemon",
        "active_profile": active_profile(),
        "available_profiles": available_profiles(),
        "managers": managers(),
        "power": battery_info(),
        "backlight": brightness() or "nenhum dispositivo de retroiluminação",
        "suspend": suspend_status(),
        "lid": lid_behavior(),
    }


def set_profile(name: str, ctx) -> Result:
    mapping = profile_map()
    if name not in mapping:
        return Result(EXIT_USAGE, message=f"Perfil desconhecido: {name}")
    if not command_exists("powerprofilesctl"):
        return Result(EXIT_UNAVAILABLE, message="powerprofilesctl não está disponível.")
    target = mapping[name]["power_profiles_daemon"]
    supported = {item["name"] for item in available_profiles()}
    if target not in supported:
        return Result(EXIT_UNAVAILABLE, {"supported": sorted(supported)}, f"O perfil {target} não é suportado pelo power-profiles-daemon.")
    current = active_profile()
    if current == target:
        return Result(EXIT_OK, {"profile": name, "power_profiles_daemon": target}, "O perfil solicitado já está ativo.")
    if ctx.dry_run:
        return Result(EXIT_OK, {"from": current, "to": target}, f"Dry-run: o perfil mudaria de {current} para {target}.")
    if not confirm(f"Alterar o perfil de energia de {current} para {target}?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, {"from": current, "to": target}, "Alteração cancelada; confirme com --yes.")
    backup = paths.rice_state() / "power" / "previous-profile.json"
    write_json(backup, {"profile": current, "saved_at": datetime.now().isoformat()})
    result = run(["powerprofilesctl", "set", target], timeout=ctx.timeout)
    if not result.ok:
        return failed(result, "Não foi possível alterar o perfil")
    append_jsonl(paths.rice_state() / "power" / "changes.jsonl", {"timestamp": datetime.now().isoformat(), "from": current, "to": target})
    from rice_core.events.bus import EventBus
    try:
        EventBus().publish("power.profile.changed", "power", {"profile": target, "previous": current})
    except Exception:
        pass
    return Result(EXIT_OK, {"previous": current, "active": active_profile(), "backup": str(backup)}, "Perfil de energia alterado.")


def handle(args, ctx) -> Result:
    action = args.action or "status"
    if action == "status":
        return Result(EXIT_OK, status_data())
    if action == "profiles":
        return Result(EXIT_OK, {"rice_profiles": profile_map(), "power_profiles_daemon": available_profiles(), "active": active_profile()})
    if action == "set":
        return set_profile(args.profile, ctx)
    if action == "previous":
        previous = read_json(paths.rice_state() / "power" / "previous-profile.json", None)
        if not previous or not previous.get("profile"):
            return Result(EXIT_UNAVAILABLE, message="Não há perfil anterior registrado.")
        reverse = {value["power_profiles_daemon"]: key for key, value in profile_map().items()}
        name = reverse.get(previous["profile"])
        if not name:
            return Result(EXIT_ERROR, message=f"Perfil anterior desconhecido: {previous['profile']}")
        return set_profile(name, ctx)
    if action == "battery":
        return Result(EXIT_OK, battery_info())
    if action == "suspend-status":
        return Result(EXIT_OK, suspend_status())
    if action == "doctor":
        items = checks(ctx)
        lines = [f"[{item['status']:<13}] {item['check']}: {item['detail']}" for item in items]
        return Result(EXIT_ERROR if any(item["status"] == "ERROR" for item in items) else EXIT_OK, items, "Diagnóstico de energia.", lines)
    return Result(EXIT_USAGE, message="Use rice power --help.")


def checks(ctx) -> list[dict]:
    items = []
    found = managers()
    active = [name for name, info in found.items() if info.get("service") == "active"]
    if len(active) > 1:
        items.append(doctor_item(MODULE, "Gerenciadores de energia", "WARNING", "mais de um gerenciador ativo: " + ", ".join(active)))
    else:
        items.append(doctor_item(MODULE, "Gerenciadores de energia", "OK" if active else "WARNING",
                                 "ativo: " + ", ".join(active) if active else "nenhum gerenciador ativo"))
    state = service_state("power-profiles-daemon.service")
    items.append(doctor_item(MODULE, "power-profiles-daemon", "OK" if state == "active" else "ERROR", f"{state}; perfil {active_profile()}"))
    battery = battery_info()
    items.append(doctor_item(MODULE, "Bateria", "OK" if battery["battery_present"] else "NOT_AVAILABLE",
                             "presente" if battery["battery_present"] else "nenhuma bateria; computador de mesa"))
    suspend = suspend_status()
    items.append(doctor_item(MODULE, "Suspensão", "WARNING" if suspend.get("suspend.target") == "masked" else "OK",
                             f"suspend.target {suspend.get('suspend.target')}; CanSuspend {suspend.get('can_suspend')}"))
    items.append(doctor_item(MODULE, "Brilho", "OK" if brightness() else "NOT_AVAILABLE",
                             "dispositivo disponível" if brightness() else "nenhum dispositivo de retroiluminação"))
    return items
