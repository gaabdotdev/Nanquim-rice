"""Comandos do Hyprland e das áreas de trabalho."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared" / "libraries"))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "core"))

from rice_core import paths  # noqa: E402
from rice_core.ipc import hyprland  # noqa: E402
from rice_module import (  # noqa: E402
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    doctor_item,
    failed,
    run,
)

MODULE = "hyprland"
CONFIG = Path(__file__).resolve().parents[1] / "config" / "hyprland.lua"


def register(sub) -> None:
    hypr = sub.add_parser("hyprland", help="configuração e estado do Hyprland")
    actions = hypr.add_subparsers(dest="action")
    actions.add_parser("status", help="versão, monitores e erros de configuração")
    actions.add_parser("validate", help="valida a configuração do repositório")
    actions.add_parser("binds", help="lista os atalhos registrados na sessão")
    actions.add_parser("reload", help="recarrega a configuração ativa")
    actions.add_parser("windows", help="lista as janelas")

    workspace = sub.add_parser("workspace", help="áreas de trabalho nativas")
    ws = workspace.add_subparsers(dest="action")
    ws.add_parser("list", help="lista as áreas de trabalho")
    switch = ws.add_parser("switch", help="muda para uma área de trabalho")
    switch.add_argument("target", help="número de 1 a 99, nome ou previous")
    move = ws.add_parser("move", help="move a janela ativa para uma área de trabalho")
    move.add_argument("target")
    move.add_argument("--follow", action="store_true", help="acompanha a janela")
    ws.add_parser("previous", help="volta à área de trabalho anterior")
    ws.add_parser("monitors", help="lista os monitores e os modos disponíveis")
    special = ws.add_parser("scratchpad", help="alterna o scratchpad special:rice")
    special.add_argument("--name", default="rice")


def _ipc_guard() -> Result | None:
    if not hyprland.available():
        return Result(EXIT_UNAVAILABLE, message="O IPC do Hyprland não está disponível nesta sessão.")
    return None


def _target(value: str) -> str | None:
    if value == "previous":
        return "previous"
    if re.fullmatch(r"[1-9][0-9]?", value):
        return value
    if re.fullmatch(r"name:[A-Za-z0-9._-]{1,64}", value):
        return value
    if re.fullmatch(r"special:[A-Za-z0-9._-]{1,64}", value):
        return value
    return None


def _dispatch(expression: str, ctx) -> Result:
    try:
        response = hyprland.dispatch(expression, timeout=ctx.timeout).strip()
    except hyprland.HyprlandUnavailable as exc:
        return Result(EXIT_UNAVAILABLE, message=str(exc))
    if response and response != "ok":
        return Result(EXIT_ERROR, {"response": response, "dispatcher": expression}, f"Hyprland respondeu: {response}")
    return Result(EXIT_OK, {"dispatcher": expression, "response": response or "ok"}, "Comando enviado ao Hyprland.")


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    if args.command == "hyprland":
        if action == "validate":
            result = run(["Hyprland", "--verify-config", "-c", str(CONFIG)], timeout=30)
            ok = result.returncode == 0 and "config ok" in result.stdout
            output = (result.stdout + result.stderr).strip().splitlines()
            summary = [line for line in output if not line.startswith("DEBUG")]
            return Result(EXIT_OK if ok else EXIT_ERROR, {"file": str(CONFIG), "exit_code": result.returncode, "output": summary},
                          "Configuração do repositório válida." if ok else "Configuração do repositório inválida.")
        guard = _ipc_guard()
        if guard:
            return guard
        if action == "status":
            version = run(["hyprctl", "version"], timeout=ctx.timeout)
            errors = hyprland.request("configerrors", timeout=ctx.timeout).strip()
            monitors = hyprland.request_json("monitors", timeout=ctx.timeout)
            active = hyprland.request_json("activeworkspace", timeout=ctx.timeout)
            live = paths.config_home() / "hypr" / "hyprland.lua"
            return Result(EXIT_OK, {
                "version": version.stdout.splitlines()[0] if version.stdout else None,
                "active_config": str(live),
                "active_config_is_symlink": live.is_symlink(),
                "active_config_target": os.readlink(live) if live.is_symlink() else None,
                "repository_config": str(CONFIG),
                "config_errors": errors or None,
                "active_workspace": active.get("name"),
                "monitors": [
                    {"name": m.get("name"), "width": m.get("width"), "height": m.get("height"),
                     "refresh_rate": m.get("refreshRate"), "scale": m.get("scale")}
                    for m in monitors
                ],
            })
        if action == "binds":
            binds = hyprland.request_json("binds", timeout=ctx.timeout)
            return Result(EXIT_OK, [
                {"modmask": b.get("modmask"), "key": b.get("key"), "submap": b.get("submap"),
                 "description": b.get("description"), "dispatcher": b.get("dispatcher")}
                for b in binds
            ], f"{len(binds)} atalho(s).")
        if action == "windows":
            clients = hyprland.request_json("clients", timeout=ctx.timeout)
            return Result(EXIT_OK, [
                {"address": c.get("address"), "class": c.get("class"), "title": c.get("title"),
                 "workspace": (c.get("workspace") or {}).get("name"), "floating": c.get("floating"),
                 "monitor": c.get("monitor")}
                for c in clients
            ], f"{len(clients)} janela(s).")
        if action == "reload":
            if ctx.dry_run:
                return Result(EXIT_OK, message="Dry-run: hyprctl reload seria executado.")
            result = run(["hyprctl", "reload"], timeout=ctx.timeout)
            if not result.ok:
                return failed(result, "Falha ao recarregar")
            errors = hyprland.request("configerrors", timeout=ctx.timeout).strip()
            return Result(EXIT_ERROR if errors else EXIT_OK, {"config_errors": errors or None},
                          "Configuração recarregada." if not errors else "Configuração recarregada com erros.")

    if action in {"switch", "move"} and _target(args.target) is None:
        return Result(EXIT_USAGE, message=f"Área de trabalho inválida: {args.target}")
    if action == "scratchpad" and not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", args.name):
        return Result(EXIT_USAGE, message="Nome de scratchpad inválido.")

    guard = _ipc_guard()
    if guard:
        return guard
    if action == "list":
        workspaces = hyprland.request_json("workspaces", timeout=ctx.timeout)
        active = hyprland.request_json("activeworkspace", timeout=ctx.timeout)
        return Result(EXIT_OK, {
            "active": active.get("name"),
            "workspaces": sorted([
                {"id": w.get("id"), "name": w.get("name"), "monitor": w.get("monitor"), "windows": w.get("windows")}
                for w in workspaces
            ], key=lambda item: item["id"]),
        })
    if action == "monitors":
        monitors = hyprland.request_json("monitors all", timeout=ctx.timeout)
        return Result(EXIT_OK, [
            {"name": m.get("name"), "description": m.get("description"), "width": m.get("width"),
             "height": m.get("height"), "refresh_rate": m.get("refreshRate"), "scale": m.get("scale"),
             "disabled": m.get("disabled"), "available_modes": m.get("availableModes")}
            for m in monitors
        ])
    if action in {"switch", "move"}:
        target = _target(args.target)
        if target is None:
            return Result(EXIT_USAGE, message=f"Área de trabalho inválida: {args.target}")
        if ctx.dry_run:
            return Result(EXIT_OK, message=f"Dry-run: {action} {target}")
        if action == "switch":
            return _dispatch(f'hl.dsp.focus({{ workspace = "{target}" }})', ctx)
        follow = "true" if args.follow else "false"
        return _dispatch(f'hl.dsp.window.move({{ workspace = "{target}", follow = {follow} }})', ctx)
    if action == "previous":
        if ctx.dry_run:
            return Result(EXIT_OK, message="Dry-run: voltar à área anterior")
        return _dispatch('hl.dsp.focus({ workspace = "previous" })', ctx)
    if action == "scratchpad":
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", args.name):
            return Result(EXIT_USAGE, message="Nome de scratchpad inválido.")
        return _dispatch(f'hl.dsp.workspace.toggle_special("{args.name}")', ctx)
    return Result(EXIT_USAGE, message="Use rice workspace --help ou rice hyprland --help.")


def checks(ctx) -> list[dict]:
    items = []
    result = run(["Hyprland", "--verify-config", "-c", str(CONFIG)], timeout=30)
    if result.missing:
        items.append(doctor_item(MODULE, "Configuração do repositório", "NOT_AVAILABLE", "Hyprland não encontrado"))
    elif result.returncode == 0 and "config ok" in result.stdout:
        items.append(doctor_item(MODULE, "Configuração do repositório", "OK", f"{CONFIG} aceita pelo Hyprland"))
    else:
        items.append(doctor_item(MODULE, "Configuração do repositório", "ERROR", (result.stdout + result.stderr).strip()[-300:]))

    if not hyprland.available():
        items.append(doctor_item(MODULE, "Sessão Hyprland", "NOT_AVAILABLE", "IPC indisponível"))
        return items
    try:
        monitors = hyprland.request_json("monitors", timeout=ctx.timeout)
        description = ", ".join(f"{m['name']} {m['width']}x{m['height']}@{m['refreshRate']:.2f}Hz escala {m['scale']}" for m in monitors)
        items.append(doctor_item(MODULE, "Monitores", "OK" if monitors else "WARNING", description or "nenhum monitor"))
        devices = hyprland.request_json("devices", timeout=ctx.timeout)
        keyboards = devices.get("keyboards") or []
        main = [k for k in keyboards if k.get("main")] or keyboards
        layout = ", ".join(sorted({f"{k.get('layout')} {k.get('variant')}".strip() for k in main}))
        items.append(doctor_item(MODULE, "Teclado", "OK" if keyboards else "WARNING", f"{len(keyboards)} dispositivo(s); layout {layout}"))
        mice = devices.get("mice") or []
        items.append(doctor_item(MODULE, "Mouse", "OK" if mice else "NOT_AVAILABLE", ", ".join(m.get("name", "") for m in mice) or "nenhum mouse"))
        touch = [m for m in mice if "touchpad" in m.get("name", "").lower()]
        items.append(doctor_item(MODULE, "Touchpad", "OK" if touch else "NOT_AVAILABLE",
                                 ", ".join(m["name"] for m in touch) if touch else "nenhum touchpad conectado"))
        binds = hyprland.request_json("binds", timeout=ctx.timeout)
        numbers = {b.get("key") for b in binds if b.get("modmask") == 64 and str(b.get("key", "")).isdigit()}
        missing = [str(i) for i in range(1, 10) if str(i) not in numbers]
        items.append(doctor_item(MODULE, "Atalhos SUPER + 1...9", "OK" if not missing else "WARNING",
                                 "registrados" if not missing else f"ausentes: {', '.join(missing)}"))
        live = paths.config_home() / "hypr" / "hyprland.lua"
        if live.is_symlink() and live.resolve() == CONFIG.resolve():
            items.append(doctor_item(MODULE, "Configuração ativa", "OK", "aponta para a configuração do repositório"))
        else:
            items.append(doctor_item(MODULE, "Configuração ativa", "WARNING",
                                     f"{live} ainda não aponta para a configuração do repositório; veja rice install hyprland --dry-run"))
    except Exception as exc:
        items.append(doctor_item(MODULE, "Consulta IPC", "ERROR", str(exc)))
    return items
