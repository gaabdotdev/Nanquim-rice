"""Notificações da sessão pelo mako."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

from rice_module import (  # noqa: E402
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    command_exists,
    doctor_item,
    package_installed,
    run,
    unavailable,
)

MODULE = "notifications"
DND_MODE = "do-not-disturb"
START = MODULE_DIR / "scripts" / "start-daemon.sh"


def register(sub) -> None:
    notifications = sub.add_parser("notifications", help="daemon de notificações e modo não perturbe")
    actions = notifications.add_subparsers(dest="action")
    actions.add_parser("status")
    dnd = actions.add_parser("dnd", help="modo não perturbe")
    dnd.add_argument("dnd_action", nargs="?", choices=["status", "enable", "disable", "toggle"], default="status")
    actions.add_parser("clear", help="dispensa as notificações visíveis")
    actions.add_parser("history", help="histórico mantido pelo mako")
    actions.add_parser("restore", help="restaura a última notificação dispensada")
    actions.add_parser("start", help="inicia o mako se nenhum daemon estiver registrado")
    send = actions.add_parser("send", help="envia uma notificação de teste")
    send.add_argument("summary")
    send.add_argument("body", nargs="?")
    send.add_argument("--urgency", choices=["low", "normal", "critical"], default="normal")


def owner() -> dict:
    if not command_exists("busctl"):
        return {"registered": False, "detail": "busctl indisponível"}
    result = run(["busctl", "--user", "status", "org.freedesktop.Notifications"], timeout=5)
    if not result.ok:
        return {"registered": False, "owner": None}
    info = {"registered": True}
    for line in result.stdout.splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            if key in {"PID", "Comm", "CommandLine", "Unit"}:
                info[key.lower()] = value.strip()
    return info


def modes() -> list[str] | None:
    if not command_exists("makoctl"):
        return None
    result = run(["makoctl", "mode"], timeout=5)
    if not result.ok:
        return None
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def status() -> Result:
    current_owner = owner()
    active_modes = modes()
    data = {
        "daemon_registered": current_owner.get("registered", False),
        "daemon": current_owner,
        "mako_installed": command_exists("mako"),
        "makoctl_installed": command_exists("makoctl"),
        "package_mako_notifier": package_installed("mako-notifier"),
        "notify_send": command_exists("notify-send"),
        "modes": active_modes,
        "do_not_disturb": None if active_modes is None else DND_MODE in active_modes,
        "alternatives_installed": {
            "dunst": command_exists("dunst"),
            "swaync": command_exists("swaync"),
        },
    }
    if not current_owner.get("registered"):
        message = "Nenhum daemon de notificações está registrado em org.freedesktop.Notifications."
        if not data["mako_installed"]:
            message += " O mako não está instalado; pacote Debian: mako-notifier."
        return Result(EXIT_UNAVAILABLE, data, message)
    return Result(EXIT_OK, data, "Estado das notificações.")


def require_makoctl() -> Result | None:
    if not command_exists("makoctl"):
        return unavailable("makoctl", "mako-notifier")
    if not owner().get("registered"):
        return Result(EXIT_UNAVAILABLE, message="Nenhum daemon de notificações está em execução.")
    return None


def dnd(action: str, ctx) -> Result:
    guard = require_makoctl()
    if guard:
        return guard
    active = modes()
    if active is None:
        return Result(EXIT_UNAVAILABLE, message="Não foi possível consultar os modos do mako.")
    enabled = DND_MODE in active
    if action == "status":
        return Result(EXIT_OK, {"do_not_disturb": enabled, "modes": active})
    target = (not enabled) if action == "toggle" else action == "enable"
    if target == enabled:
        return Result(EXIT_OK, {"do_not_disturb": enabled, "changed": False}, "O modo não perturbe já está " + ("ativado." if enabled else "desativado."))
    if ctx.dry_run:
        return Result(EXIT_OK, {"do_not_disturb": enabled, "would_set": target}, "Dry-run: o modo não foi alterado.")
    result = run(["makoctl", "mode", "-a" if target else "-r", DND_MODE], timeout=5)
    if not result.ok:
        return Result(EXIT_ERROR, message="Falha ao alterar o modo: " + (result.stderr or result.stdout).strip())
    return Result(EXIT_OK, {"do_not_disturb": target, "changed": True, "modes": modes()},
                  "Modo não perturbe ativado." if target else "Modo não perturbe desativado.")


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    if action == "status":
        return status()
    if action == "dnd":
        return dnd(args.dnd_action, ctx)
    if action == "start":
        if ctx.dry_run:
            return Result(EXIT_OK, {"command": [str(START)], "owner": owner()}, "Dry-run: o daemon não foi iniciado.")
        result = run(["bash", str(START)], timeout=10)
        return Result(EXIT_OK if result.ok else EXIT_ERROR, {"output": result.stdout.strip(), "owner": owner()}, result.stdout.strip() or result.stderr.strip())
    if action == "send":
        if not command_exists("notify-send"):
            return unavailable("notify-send", "libnotify-bin")
        if not owner().get("registered"):
            return Result(EXIT_UNAVAILABLE, message="Nenhum daemon de notificações está em execução; a notificação não foi enviada.")
        argv = ["notify-send", "--app-name=RICE", f"--urgency={args.urgency}", args.summary]
        if args.body:
            argv.append(args.body)
        if ctx.dry_run:
            return Result(EXIT_OK, {"command": argv}, "Dry-run: a notificação não foi enviada.")
        result = run(argv, timeout=5)
        return Result(EXIT_OK if result.ok else EXIT_ERROR, {"exit_code": result.returncode}, "Notificação enviada." if result.ok else result.stderr.strip())

    guard = require_makoctl()
    if guard:
        return guard
    if action == "clear":
        if ctx.dry_run:
            return Result(EXIT_OK, message="Dry-run: as notificações não foram dispensadas.")
        result = run(["makoctl", "dismiss", "--all"], timeout=5)
        return Result(EXIT_OK if result.ok else EXIT_ERROR, message="Notificações dispensadas." if result.ok else (result.stderr or result.stdout).strip())
    if action == "restore":
        result = run(["makoctl", "restore"], timeout=5)
        return Result(EXIT_OK if result.ok else EXIT_ERROR, message="Última notificação restaurada." if result.ok else (result.stderr or result.stdout).strip())
    if action == "history":
        result = run(["makoctl", "history"], timeout=5)
        if not result.ok:
            return Result(EXIT_ERROR, message=(result.stderr or result.stdout).strip())
        lines = [line for line in result.stdout.splitlines() if line.strip()]
        return Result(EXIT_OK, {"history": lines}, f"{len(lines)} linha(s) no histórico.", lines if not ctx.json else [])
    return Result(EXIT_USAGE, message=f"Ação desconhecida: {action}")


def checks(ctx) -> list[dict]:
    current = owner()
    items = []
    if current.get("registered"):
        items.append(doctor_item(MODULE, "Daemon de notificações", "OK", f"registrado por {current.get('comm', 'processo desconhecido')}, PID {current.get('pid', '?')}"))
    else:
        items.append(doctor_item(MODULE, "Daemon de notificações", "WARNING", "nenhum processo possui org.freedesktop.Notifications"))
    items.append(doctor_item(MODULE, "mako", "OK" if command_exists("mako") else "NOT_AVAILABLE",
                             "mako instalado" if command_exists("mako") else "mako ausente; pacote Debian mako-notifier, candidato disponível nos repositórios"))
    items.append(doctor_item(MODULE, "notify-send", "OK" if command_exists("notify-send") else "NOT_AVAILABLE",
                             "notify-send disponível" if command_exists("notify-send") else "notify-send ausente"))
    config = Path.home() / ".config" / "mako" / "config"
    return items
