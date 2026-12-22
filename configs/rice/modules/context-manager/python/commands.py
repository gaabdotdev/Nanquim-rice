"""Perfis operacionais do RICE, ativados explicitamente."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
from rice_core.events.bus import EventBus  # noqa: E402
from rice_core.state.store import read_json, write_json  # noqa: E402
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
    run,
)

MODULE = "context-manager"
CONFIG_DIR = MODULE_DIR / "config"
ORDER = ["general", "development", "ai-lab", "homelab", "media", "presentation", "battery-saver"]
TERMINAL = ROOT / "modules" / "terminal" / "bin" / "rice-terminal"


def register(sub) -> None:
    context = sub.add_parser("context", help="perfis operacionais")
    actions = context.add_subparsers(dest="action")
    actions.add_parser("list", help="lista os perfis")
    actions.add_parser("status", help="perfil atual e anterior")
    show = actions.add_parser("show", help="mostra a definição de um perfil")
    show.add_argument("name")
    activate = actions.add_parser("activate", help="ativa um perfil")
    activate.add_argument("name")
    activate.add_argument("--open-session", action="store_true", help="abre a sessão do Kitty definida pelo perfil, se ainda não estiver aberta")
    activate.add_argument("--apply-settings", action="store_true", help="aplica modo não perturbe e perfil de energia definidos pelo perfil")
    previous = actions.add_parser("previous", help="volta ao perfil anterior")
    previous.add_argument("--open-session", action="store_true")
    previous.add_argument("--apply-settings", action="store_true")


def profiles() -> dict[str, dict]:
    found = {}
    for path in sorted(CONFIG_DIR.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            found[path.stem] = {"name": path.stem, "error": str(exc), "file": str(path)}
            continue
        if isinstance(data, dict):
            data["file"] = str(path)
            found[str(data.get("name") or path.stem)] = data
    ordered = {name: found[name] for name in ORDER if name in found}
    for name, data in found.items():
        ordered.setdefault(name, data)
    return ordered


def state_path() -> Path:
    return paths.rice_state() / "context" / "state.json"


def load_state() -> dict:
    data = read_json(state_path(), {})
    return data if isinstance(data, dict) else {}


def session_open(session: str) -> bool | None:
    if not command_exists("hyprctl"):
        return None
    result = run(["hyprctl", "-j", "clients"], timeout=5)
    if not result.ok:
        return None
    import json

    try:
        clients = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    expected = f"rice-session-{session}"
    return any(client.get("class") == expected or client.get("initialClass") == expected for client in clients)


def tool_status(profile: dict) -> list[dict]:
    return [{"tool": tool, "available": command_exists(str(tool))} for tool in profile.get("tools") or []]


def publish(previous: str | None, current: str) -> None:
    try:
        EventBus().publish("context.changed", "context-manager", {"previous": previous, "current": current})
    except Exception:
        pass


def apply_settings(profile: dict, ctx) -> list[dict]:
    results = []
    if profile.get("do_not_disturb") is True:
        if not command_exists("makoctl"):
            results.append({"setting": "do_not_disturb", "applied": False, "reason": "makoctl indisponível"})
        else:
            result = run(["makoctl", "mode", "-a", "do-not-disturb"], timeout=5)
            results.append({"setting": "do_not_disturb", "applied": result.ok, "reason": None if result.ok else (result.stderr or result.stdout).strip()})
    elif profile.get("do_not_disturb") is False and load_state().get("dnd_applied_by_context") and command_exists("makoctl"):
        result = run(["makoctl", "mode", "-r", "do-not-disturb"], timeout=5)
        results.append({"setting": "do_not_disturb", "applied": result.ok, "value": False})

    desired = profile.get("power_profile")
    previous_power = load_state().get("power_profile_before_context")
    if desired:
        if not command_exists("powerprofilesctl"):
            results.append({"setting": "power_profile", "applied": False, "reason": "powerprofilesctl indisponível"})
        elif not confirm(f"Alterar o perfil de energia para {desired}?", assume_yes=ctx.yes):
            results.append({"setting": "power_profile", "applied": False, "reason": "confirmação não recebida"})
        else:
            current = run(["powerprofilesctl", "get"], timeout=5).stdout.strip()
            result = run(["powerprofilesctl", "set", str(desired)], timeout=10)
            results.append({"setting": "power_profile", "applied": result.ok, "previous": current, "requested": desired})
            if result.ok:
                state = load_state()
                state.setdefault("power_profile_before_context", current)
                paths.ensure_private_dir(state_path().parent)
                write_json(state_path(), state)
    elif previous_power and command_exists("powerprofilesctl"):
        if confirm(f"Restaurar o perfil de energia anterior ({previous_power})?", assume_yes=ctx.yes):
            result = run(["powerprofilesctl", "set", str(previous_power)], timeout=10)
            results.append({"setting": "power_profile", "applied": result.ok, "restored": previous_power})
            if result.ok:
                state = load_state()
                state.pop("power_profile_before_context", None)
                write_json(state_path(), state)
        else:
            results.append({"setting": "power_profile", "applied": False, "reason": "restauração não confirmada", "previous": previous_power})
    return results


def open_session(session: str, ctx) -> dict:
    if not TERMINAL.is_file():
        return {"session": session, "opened": False, "reason": "rice-terminal ausente"}
    opened = session_open(session)
    if opened:
        return {"session": session, "opened": False, "already_open": True}
    if ctx.dry_run:
        return {"session": session, "opened": False, "dry_run": True}
    process = subprocess.Popen(
        ["bash", str(TERMINAL), "session", session],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return {"session": session, "opened": True, "launcher_pid": process.pid}


def activate(name: str, args, ctx) -> Result:
    available = profiles()
    if name not in available:
        return Result(EXIT_USAGE, {"available": list(available)}, f"Perfil desconhecido: {name}. Disponíveis: {', '.join(available)}")
    profile = available[name]
    if profile.get("error"):
        return Result(EXIT_ERROR, profile, f"Perfil inválido: {profile['error']}")
    state = load_state()
    current = state.get("current")
    unchanged = current == name
    data = {
        "profile": name,
        "previous": state.get("previous") if unchanged else current,
        "already_active": unchanged,
        "kitty_session": profile.get("kitty_session"),
        "applications": profile.get("applications") or [],
        "workspaces": profile.get("workspaces") or [],
        "tools": tool_status(profile),
        "suggested": {
            "do_not_disturb": profile.get("do_not_disturb"),
            "power_profile": profile.get("power_profile"),
        },
        "actions": [],
        "applications_closed": [],
    }
    if ctx.dry_run:
        data["dry_run"] = True
        return Result(EXIT_OK, data, f"Dry-run: o perfil {name} não foi ativado.")

    if not unchanged:
        history = list(state.get("history") or [])
        history.append({"from": current, "to": name, "at": datetime.now().isoformat()})
        state.update({
            "current": name,
            "previous": current,
            "activated_at": datetime.now().isoformat(),
            "history": history[-50:],
        })
        paths.ensure_private_dir(state_path().parent)
        write_json(state_path(), state)
        publish(current, name)

    if getattr(args, "open_session", False) and profile.get("kitty_session"):
        data["actions"].append(open_session(str(profile["kitty_session"]), ctx))
    elif profile.get("kitty_session"):
        data["actions"].append({
            "session": profile["kitty_session"],
            "opened": False,
            "command": f"rice terminal session {profile['kitty_session']}",
            "reason": "a sessão só é aberta com --open-session",
        })

    if getattr(args, "apply_settings", False):
        settings = apply_settings(profile, ctx)
        data["actions"].extend(settings)
        if any(item.get("setting") == "do_not_disturb" and item.get("applied") for item in settings):
            state = load_state()
            state["dnd_applied_by_context"] = profile.get("do_not_disturb") is True
            write_json(state_path(), state)

    message = f"O perfil {name} já estava ativo." if unchanged else f"Perfil {name} ativado."
    if not getattr(args, "apply_settings", False) and (profile.get("power_profile") or profile.get("do_not_disturb")):
        message += " As configurações sugeridas de energia e notificações não foram aplicadas; use --apply-settings."
    return Result(EXIT_OK, data, message)


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    available = profiles()
    if action == "list":
        rows = [{
            "name": name,
            "title": profile.get("title"),
            "description": profile.get("description"),
            "kitty_session": profile.get("kitty_session"),
            "power_profile": profile.get("power_profile"),
            "do_not_disturb": profile.get("do_not_disturb"),
        } for name, profile in available.items()]
        return Result(EXIT_OK, rows, f"{len(rows)} perfil(is).")
    if action == "status":
        state = load_state()
        return Result(EXIT_OK, {
            "current": state.get("current"),
            "previous": state.get("previous"),
            "activated_at": state.get("activated_at"),
            "history": (state.get("history") or [])[-5:],
        }, "Nenhum perfil foi ativado." if not state.get("current") else f"Perfil atual: {state.get('current')}.")
    if action == "show":
        if args.name not in available:
            return Result(EXIT_USAGE, message=f"Perfil desconhecido: {args.name}")
        return Result(EXIT_OK, available[args.name])
    if action == "activate":
        return activate(args.name, args, ctx)
    if action == "previous":
        previous = load_state().get("previous")
        if not previous:
            return Result(EXIT_UNAVAILABLE, message="Não há perfil anterior registrado.")
        return activate(previous, args, ctx)
    return Result(EXIT_USAGE, message=f"Ação desconhecida: {action}")


def checks(ctx) -> list[dict]:
    available = profiles()
    items = []
    missing = [name for name in ORDER if name not in available]
    invalid = [name for name, profile in available.items() if profile.get("error")]
    if missing or invalid:
        items.append(doctor_item(MODULE, "Perfis", "ERROR", f"ausentes: {missing or 'nenhum'}; inválidos: {invalid or 'nenhum'}"))
    else:
        items.append(doctor_item(MODULE, "Perfis", "OK", f"{len(available)} perfis: {', '.join(available)}"))
    sessions_dir = ROOT / "modules" / "terminal" / "kitty" / "sessions"
    missing_sessions = []
    for profile in available.values():
        session = profile.get("kitty_session")
        if session and not (sessions_dir / f"{session}.conf").is_file():
            missing_sessions.append(session)
    items.append(doctor_item(MODULE, "Sessões do Kitty referenciadas", "OK" if not missing_sessions else "ERROR",
                             "todas as sessões referenciadas existem" if not missing_sessions else f"ausentes: {', '.join(missing_sessions)}"))
    state = load_state()
    items.append(doctor_item(MODULE, "Perfil atual", "OK", state.get("current") or "nenhum perfil ativado"))
    return items
