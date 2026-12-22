#!/usr/bin/env python3
"""Interface de linha de comando da RICE Island.

Controla o processo Quickshell da ilha por IPC. Os comandos de simulação
alteram somente o estado simulado da ilha.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ISLAND_DIR = Path(__file__).resolve().parents[1]
ENTRY = ISLAND_DIR / "shell.qml"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "rice" / "island"
LOG_FILE = RUNTIME / "quickshell.log"

SIMULATIONS = {
    "volume": "volume",
    "volume-muted": "volume-muted",
    "notification": "notification",
    "media": "media",
    "device": "device",
    "task-completed": "task-completed",
    "task-failed": "task-failed",
}


def quickshell() -> str | None:
    return shutil.which("qs") or shutil.which("quickshell")


def run_qs(arguments: list[str], timeout: float = 5.0) -> subprocess.CompletedProcess:
    binary = quickshell()
    if binary is None:
        return subprocess.CompletedProcess(arguments, 127, "", "Quickshell não está instalado.")
    return subprocess.run(
        [binary, "-p", str(ENTRY), *arguments],
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def is_running() -> bool:
    if quickshell() is None or not ENTRY.is_file():
        return False
    result = run_qs(["ipc", "show"])
    return result.returncode == 0 and "target island" in result.stdout


def ipc(function: str, *arguments: str) -> tuple[int, object, str]:
    result = run_qs(["ipc", "call", "island", function, *arguments])
    output = result.stdout.strip()
    if result.returncode != 0:
        return result.returncode or 1, None, (result.stderr or output).strip()
    try:
        return 0, json.loads(output), ""
    except json.JSONDecodeError:
        return 0, output, ""


def start(environment: dict[str, str] | None = None) -> tuple[bool, str]:
    if is_running():
        return True, "A RICE Island já está em execução."
    binary = quickshell()
    if binary is None:
        return False, "Quickshell não está instalado."
    if not os.environ.get("WAYLAND_DISPLAY"):
        return False, "Nenhuma sessão Wayland está disponível."
    RUNTIME.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if environment:
        env.update(environment)
    with LOG_FILE.open("a", encoding="utf-8") as log:
        completed = subprocess.run(
            [binary, "-d", "-p", str(ENTRY), "--no-duplicate"],
            text=True,
            stdout=log,
            stderr=log,
            env=env,
            timeout=10,
            check=False,
        )
    if completed.returncode != 0:
        return False, f"O Quickshell encerrou com código {completed.returncode}. Log: {LOG_FILE}"
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if is_running():
            return True, "RICE Island iniciada."
        time.sleep(0.1)
    return False, f"A RICE Island não respondeu ao IPC. Log: {LOG_FILE}"


def stop() -> tuple[bool, str]:
    if not is_running():
        return True, "A RICE Island não estava em execução."
    ipc("quit")
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if not is_running():
            return True, "RICE Island encerrada."
        time.sleep(0.1)
    result = run_qs(["kill"])
    if result.returncode == 0:
        return True, "RICE Island encerrada."
    return False, (result.stderr or result.stdout).strip()


def emit(as_json: bool, ok: bool, message: str, data: object = None, code: int | None = None) -> int:
    exit_code = (0 if ok else 1) if code is None else code
    if as_json:
        print(json.dumps({
            "ok": ok,
            "command": "island",
            "exit_code": exit_code,
            "message": message,
            "data": data,
        }, ensure_ascii=False, indent=2))
    else:
        if message:
            print(message)
        if data is not None and not isinstance(data, str):
            print(json.dumps(data, ensure_ascii=False, indent=2))
        elif isinstance(data, str) and data:
            print(data)
    return exit_code


def status_data() -> dict:
    running = is_running()
    data: dict = {
        "running": running,
        "entry": str(ENTRY),
        "quickshell": quickshell(),
        "log": str(LOG_FILE),
    }
    if running:
        code, payload, error = ipc("status")
        if code == 0 and isinstance(payload, dict):
            data["island"] = payload
        else:
            data["error"] = error
    return data


def ensure_running(as_json: bool) -> int | None:
    if is_running():
        return None
    ok, message = start()
    if not ok:
        return emit(as_json, False, message, code=3)
    return None


def call_and_report(as_json: bool, function: str, *arguments: str, message: str) -> int:
    failure = ensure_running(as_json)
    if failure is not None:
        return failure
    code, payload, error = ipc(function, *arguments)
    if code != 0:
        return emit(as_json, False, error or "Falha na comunicação com a RICE Island.")
    ok = not (isinstance(payload, dict) and payload.get("ok") is False)
    return emit(as_json, ok, message if ok else str(payload.get("message", "Comando recusado.")), payload)


def media_command(args: argparse.Namespace, as_json: bool) -> int:
    if not is_running():
        return emit(as_json, False, "A RICE Island não está em execução. Inicie com: rice island start", code=3)
    action = args.media_action
    if action is None or action == "status":
        code, payload, error = ipc("mediaStatus")
        if code != 0 or not isinstance(payload, dict):
            return emit(as_json, False, error or "Falha na comunicação com a RICE Island.")
        media = payload.get("presentation", {}).get("media", {})
        if media.get("available"):
            message = f"Player: {media.get('player')}. Estado: {media.get('status')}. Faixa: {media.get('title') or 'sem título'}."
        else:
            message = "Nenhum player disponível."
        return emit(as_json, True, message, payload)
    if action == "show":
        return call_running(as_json, "mediaShow", "expanded" if args.expanded else "compact", message="Exibição da mídia solicitada.")
    if action == "hide":
        return call_running(as_json, "mediaHide", message="Mídia ocultada.")
    if action in {"play", "pause", "play-pause", "next", "previous"}:
        return call_running(as_json, "mediaCommand", action, message=f"Comando enviado ao player: {action}.")
    if action == "seek":
        if args.seconds < 0:
            return emit(as_json, False, "A posição precisa ser igual ou maior que zero.", code=2)
        return call_running(as_json, "mediaCommand", f"seek:{int(round(args.seconds * 1000))}", message=f"Posição solicitada: {args.seconds:g} s.")
    if action == "lyrics":
        if args.lyrics_action not in (None, "status"):
            return emit(as_json, False, "Ação de letras desconhecida.", code=2)
        code, payload, error = ipc("lyricsStatus")
        if code != 0 or not isinstance(payload, dict):
            return emit(as_json, False, error or "Falha na comunicação com a RICE Island.")
        lyrics = payload.get("lyrics", {})
        return emit(as_json, True, f"Letras: {lyrics.get('state')}. Provedor: {lyrics.get('provider') or 'nenhum'}. Linhas: {lyrics.get('lines', 0)}.", payload)
    if action == "select":
        return call_running(as_json, "selectPlayer", args.player, message="Seleção de player solicitada." if args.player else "Seleção automática de player restaurada.")
    return emit(as_json, False, "Ação de mídia desconhecida.", code=2)


def call_running(as_json: bool, function: str, *arguments: str, message: str) -> int:
    code, payload, error = ipc(function, *arguments)
    if code != 0:
        return emit(as_json, False, error or "Falha na comunicação com a RICE Island.")
    ok = not (isinstance(payload, dict) and payload.get("ok") is False)
    detail = str(payload.get("message", "Comando recusado.")) if isinstance(payload, dict) else ""
    return emit(as_json, ok, message if ok else detail, payload, code=0 if ok else 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rice island", description="RICE Island: superfície interativa do desktop.")
    parser.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("start", help="inicia a ilha")
    sub.add_parser("stop", help="encerra a ilha")
    sub.add_parser("status", help="mostra o estado da ilha")
    sub.add_parser("restart", help="reinicia a ilha")

    media = sub.add_parser("media", help="mídia exibida e controlada pela ilha")
    media_sub = media.add_subparsers(dest="media_action")
    media_sub.add_parser("status", help="mostra o estado do player usado pela ilha")
    show = media_sub.add_parser("show", help="mostra a mídia na cápsula")
    show.add_argument("--expanded", action="store_true", help="abre o player expandido")
    media_sub.add_parser("hide", help="oculta a mídia exibida")
    for action, help_text in (("play", "inicia a reprodução"), ("pause", "pausa a reprodução"),
                              ("play-pause", "alterna entre reprodução e pausa"),
                              ("next", "avança para a próxima faixa"), ("previous", "volta para a faixa anterior")):
        media_sub.add_parser(action, help=help_text)
    seek = media_sub.add_parser("seek", help="move a reprodução para uma posição absoluta, em segundos")
    seek.add_argument("seconds", type=float)
    lyrics = media_sub.add_parser("lyrics", help="letras da faixa atual")
    lyrics_sub = lyrics.add_subparsers(dest="lyrics_action")
    lyrics_sub.add_parser("status", help="mostra o estado das letras")
    select = media_sub.add_parser("select", help="seleciona manualmente o player; sem nome, volta à seleção automática")
    select.add_argument("player", nargs="?", default="")

    dev = sub.add_parser("dev", help="ferramentas de desenvolvimento e simulação")
    dev_sub = dev.add_subparsers(dest="dev_action")
    state = dev_sub.add_parser("state", help="força um estado: idle, compact ou expanded")
    state.add_argument("state", choices=["idle", "compact", "expanded"])
    simulate = dev_sub.add_parser("simulate", help="simula um evento")
    simulate.add_argument("event", choices=sorted(SIMULATIONS))
    simulate.add_argument("--priority", choices=["LOW", "NORMAL", "HIGH", "CRITICAL", "low", "normal", "high", "critical"])
    simulate.add_argument("--duration", type=int, help="duração de exibição em milissegundos")
    simulate.add_argument("--volume", type=int, help="percentual simulado de volume")
    dev_sub.add_parser("transitions", help="executa as seis transições")
    dev_sub.add_parser("reset", help="limpa eventos e retorna ao estado ocioso")
    cancel = dev_sub.add_parser("cancel", help="cancela o evento ativo ou um evento pelo identificador")
    cancel.add_argument("id", nargs="?", default="")
    tall = dev_sub.add_parser("tall", help="ativa ou desativa o conteúdo alto para testar a rolagem")
    tall.add_argument("value", choices=["on", "off"])
    motion = dev_sub.add_parser("reduced-motion", help="ativa ou desativa a redução de movimento")
    motion.add_argument("value", choices=["on", "off"])
    return parser


def main(argv: list[str] | None = None, as_json: bool = False) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--json" in argv:
        as_json = True
        argv = [item for item in argv if item != "--json"]
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)

    action = args.action
    if action is None or action == "start":
        environment = {}
        ok, message = start(environment)
        data = status_data() if ok else None
        return emit(as_json, ok, message, data, code=0 if ok else 3)

    if action == "stop":
        ok, message = stop()
        return emit(as_json, ok, message)

    if action == "restart":
        stop()
        ok, message = start()
        return emit(as_json, ok, "RICE Island reiniciada." if ok else message, status_data() if ok else None, code=0 if ok else 3)

    if action == "status":
        data = status_data()
        if data["running"] and "island" in data:
            island = data["island"]
            state = island.get("state", {})
            geometry = island.get("geometry", {})
            message = (
                f"RICE Island em execução. Estado: {state.get('currentState')}. "
                f"Destino: {state.get('targetState')}. "
                f"Geometria: {round(geometry.get('width', 0))} × {round(geometry.get('height', 0))}."
            )
        else:
            message = "RICE Island parada."
        return emit(as_json, True, message, data)

    if action == "media":
        return media_command(args, as_json)

    if action == "dev":
        dev_action = args.dev_action
        if dev_action is None:
            return emit(as_json, True, "Comandos: rice island dev state|simulate|transitions|reset|cancel|tall|reduced-motion", status_data())
        if dev_action == "state":
            return call_and_report(as_json, "state", args.state, message=f"Estado solicitado: {args.state.upper()}.")
        if dev_action == "simulate":
            value = SIMULATIONS[args.event]
            if args.priority or args.duration or args.volume is not None:
                value += ":" + (args.priority.upper() if args.priority else "")
                value += ":" + (str(args.duration) if args.duration else "")
                value += ":" + (str(args.volume) if args.volume is not None else "")
            return call_and_report(as_json, "simulate", value, message=f"Evento simulado: {args.event}.")
        if dev_action == "transitions":
            return call_and_report(as_json, "transitions", message="Sequência das seis transições iniciada.")
        if dev_action == "reset":
            return call_and_report(as_json, "reset", message="RICE Island restaurada ao estado ocioso.")
        if dev_action == "cancel":
            return call_and_report(as_json, "cancel", args.id, message="Cancelamento solicitado.")
        if dev_action == "tall":
            return call_and_report(as_json, "tall", "1" if args.value == "on" else "0", message=f"Conteúdo alto: {args.value}.")
        if dev_action == "reduced-motion":
            return call_and_report(as_json, "reducedMotion", "1" if args.value == "on" else "0", message=f"Movimento reduzido: {args.value}.")

    return emit(as_json, False, "Ação desconhecida.", code=2)


if __name__ == "__main__":
    raise SystemExit(main())
