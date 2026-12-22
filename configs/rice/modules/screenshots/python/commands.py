"""Capturas de tela e gravação sob demanda no Wayland."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
from rice_core.ipc import hyprland  # noqa: E402
from rice_core.state.store import read_json, write_json  # noqa: E402
from rice_module import (  # noqa: E402
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    command_exists,
    doctor_item,
    run,
    unavailable,
)

MODULE = "screenshots"
GEOMETRY = re.compile(r"^-?\d+,-?\d+ \d+x\d+$")


def register(sub) -> None:
    shots = sub.add_parser("screenshots", help="capturas e gravação de tela")
    actions = shots.add_subparsers(dest="action")
    for name, help_text in (
        ("capture", "captura uma região selecionada"),
        ("full", "captura todas as saídas"),
        ("region", "captura uma região selecionada"),
        ("clipboard", "captura uma região e copia para a área de transferência"),
        ("window", "captura a janela ativa"),
    ):
        command = actions.add_parser(name, help=help_text)
        command.add_argument("--output", help="arquivo de destino")
        command.add_argument("--cursor", action="store_true", help="inclui o cursor")
        command.add_argument("--geometry", help="região no formato 'x,y LxA', sem seleção interativa")
        if name != "clipboard":
            command.add_argument("--clipboard", action="store_true", help="copia também para a área de transferência")
    monitor = actions.add_parser("monitor", help="captura um monitor")
    monitor.add_argument("name", nargs="?", help="nome da saída; padrão: monitor com foco")
    monitor.add_argument("--output", help="arquivo de destino")
    monitor.add_argument("--cursor", action="store_true")
    monitor.add_argument("--clipboard", action="store_true")
    actions.add_parser("status", help="ferramentas e diretórios")
    actions.add_parser("list", help="lista capturas salvas pelo RICE")

    record = actions.add_parser("record", help="gravação de tela solicitada pelo usuário")
    record_actions = record.add_subparsers(dest="record_action")
    start = record_actions.add_parser("start", help="inicia uma gravação")
    start.add_argument("--region", action="store_true", help="seleciona uma região")
    start.add_argument("--geometry", help="região no formato 'x,y LxA'")
    start.add_argument("--monitor", help="nome da saída")
    start.add_argument("--audio", action="store_true", help="inclui o áudio da saída padrão")
    start.add_argument("--audio-device", help="fonte de áudio do PipeWire/PulseAudio")
    start.add_argument("--output", help="arquivo de destino")
    record_actions.add_parser("stop", help="encerra a gravação iniciada pelo RICE")
    record_actions.add_parser("status", help="estado da gravação")


def config() -> dict:
    deployed = paths.rice_config() / "screenshots.yaml"
    source = deployed if deployed.is_file() else MODULE_DIR / "config" / "screenshots.yaml"
    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        data = {}
    return data if isinstance(data, dict) else {}


def xdg_user_dir(name: str, fallback: str) -> Path:
    config_file = paths.config_home() / "user-dirs.dirs"
    try:
        for line in config_file.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"XDG_{name}_DIR="):
                value = line.split("=", 1)[1].strip().strip('"')
                value = value.replace("$HOME", str(paths.home()))
                path = Path(value)
                if path.is_absolute():
                    return path
    except OSError:
        pass
    return paths.home() / fallback


def output_directory(kind: str) -> Path:
    section = config().get(kind) or {}
    configured = str(section.get("directory") or "").strip()
    if configured:
        return Path(os.path.expandvars(os.path.expanduser(configured)))
    if kind == "recordings":
        base = xdg_user_dir("VIDEOS", "Vídeos")
        default_sub = "Gravações"
    else:
        base = xdg_user_dir("PICTURES", "Imagens")
        default_sub = "Screenshots"
    return base / str(section.get("subdirectory") or default_sub)


def target_file(kind: str, explicit: str | None, extension: str) -> Path:
    if explicit:
        path = Path(os.path.expanduser(explicit))
        if not path.is_absolute():
            path = Path.cwd() / path
        return path
    section = config().get(kind) or {}
    prefix = re.sub(r"[^A-Za-z0-9._-]", "-", str(section.get("filename_prefix") or "rice"))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    directory = output_directory(kind)
    candidate = directory / f"{prefix}-{stamp}.{extension}"
    counter = 1
    while candidate.exists():
        candidate = directory / f"{prefix}-{stamp}-{counter}.{extension}"
        counter += 1
    return candidate


def monitors() -> list[dict]:
    if not hyprland.available():
        return []
    try:
        data = hyprland.request_json("monitors", timeout=5)
    except Exception:
        return []
    return data if isinstance(data, list) else []


def select_region(timeout: float) -> tuple[str | None, str]:
    if not command_exists("slurp"):
        return None, "slurp não está instalado"
    result = run(["slurp"], timeout=timeout)
    geometry = result.stdout.strip()
    if result.returncode != 0 or not geometry:
        return None, "seleção cancelada"
    if not GEOMETRY.fullmatch(geometry):
        return None, f"geometria inesperada: {geometry}"
    return geometry, ""


def window_geometry() -> tuple[str | None, str]:
    if not hyprland.available():
        return None, "IPC do Hyprland indisponível"
    try:
        window = hyprland.request_json("activewindow", timeout=5)
    except Exception as exc:
        return None, str(exc)
    if not isinstance(window, dict) or not window.get("address") or "at" not in window or "size" not in window:
        return None, "nenhuma janela ativa"
    x, y = window["at"]
    width, height = window["size"]
    return f"{int(x)},{int(y)} {int(width)}x{int(height)}", ""


def copy_image(path: Path) -> tuple[bool, str]:
    if not command_exists("wl-copy"):
        return False, "wl-copy não está instalado"
    try:
        content = path.read_bytes()
        completed = subprocess.run(["wl-copy", "--type", "image/png"], input=content, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.PIPE, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if completed.returncode != 0:
        return False, completed.stderr.decode(errors="replace").strip()
    return True, ""


def capture(args, ctx, mode: str) -> Result:
    if not command_exists("grim"):
        return unavailable("grim", "grim")
    if not os.environ.get("WAYLAND_DISPLAY"):
        return Result(EXIT_UNAVAILABLE, message="Sessão Wayland indisponível.")

    argv = ["grim"]
    settings = config().get("screenshots") or {}
    if getattr(args, "cursor", False) or settings.get("include_cursor"):
        argv.append("-c")
    geometry = getattr(args, "geometry", None)
    details: dict = {"mode": mode}

    if geometry and not GEOMETRY.fullmatch(geometry):
        return Result(EXIT_USAGE, message="Geometria inválida. Use o formato 'x,y LxA'.")

    if mode in {"region", "capture", "clipboard"} and not geometry:
        if ctx.dry_run:
            details["selection"] = "interativa com slurp"
        else:
            geometry, error = select_region(max(ctx.timeout, 120))
            if geometry is None:
                return Result(EXIT_ERROR, {"cancelled": error == "seleção cancelada"}, f"Captura não realizada: {error}.")
    if mode == "window":
        geometry, error = window_geometry()
        if geometry is None:
            return Result(EXIT_UNAVAILABLE, message=f"Não foi possível obter a janela ativa: {error}")
    if mode == "monitor":
        available = monitors()
        name = getattr(args, "name", None)
        if not name:
            focused = [item for item in available if item.get("focused")]
            name = focused[0]["name"] if focused else (available[0]["name"] if available else None)
        if not name:
            return Result(EXIT_UNAVAILABLE, message="Nenhum monitor encontrado.")
        if available and name not in {item.get("name") for item in available}:
            return Result(EXIT_USAGE, {"monitors": [item.get("name") for item in available]}, f"Monitor desconhecido: {name}")
        argv += ["-o", name]
        details["monitor"] = name
    if geometry:
        argv += ["-g", geometry]
        details["geometry"] = geometry

    to_clipboard = mode == "clipboard" or bool(getattr(args, "clipboard", False)) or bool(settings.get("copy_to_clipboard"))
    extension = str(settings.get("format") or "png")
    if extension not in {"png", "jpeg", "ppm"}:
        extension = "png"
    save_file = mode != "clipboard" or bool(getattr(args, "output", None))
    destination = target_file("screenshots", getattr(args, "output", None), extension) if save_file else None

    if mode == "clipboard" and not save_file:
        if not command_exists("wl-copy"):
            return unavailable("wl-copy", "wl-clipboard")
        argv += ["-t", "png", "-"]
    else:
        argv += ["-t", extension, str(destination)]

    details["command"] = argv
    details["file"] = str(destination) if destination else None
    details["clipboard"] = to_clipboard
    if ctx.dry_run:
        return Result(EXIT_OK, details, "Dry-run: nenhuma captura foi realizada.")

    if destination:
        destination.parent.mkdir(parents=True, exist_ok=True)

    if mode == "clipboard" and not save_file:
        completed = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
        if completed.returncode != 0 or not completed.stdout:
            return Result(EXIT_ERROR, details, "Falha na captura: " + completed.stderr.decode(errors="replace").strip())
        copied = subprocess.run(["wl-copy", "--type", "image/png"], input=completed.stdout, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, timeout=10, check=False)
        if copied.returncode != 0:
            return Result(EXIT_ERROR, details, "A captura foi feita, mas não pôde ser copiada para a área de transferência.")
        details["bytes"] = len(completed.stdout)
        return Result(EXIT_OK, details, "Captura copiada para a área de transferência.")

    result = run(argv, timeout=30)
    if not result.ok or destination is None or not destination.is_file():
        return Result(EXIT_ERROR, details, "Falha na captura: " + (result.stderr or result.stdout).strip())
    details["bytes"] = destination.stat().st_size
    message = f"Captura salva em {destination}"
    if to_clipboard:
        copied, error = copy_image(destination)
        details["clipboard_copied"] = copied
        if not copied:
            message += f". Não foi possível copiar para a área de transferência: {error}"
        else:
            message += " e copiada para a área de transferência."
    return Result(EXIT_OK, details, message)


def recording_state_path() -> Path:
    return paths.rice_runtime() / "recording.json"


def recording_state() -> dict | None:
    data = read_json(recording_state_path(), None)
    if not isinstance(data, dict):
        return None
    try:
        pid = int(data["pid"])
        os.kill(pid, 0)
        command = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except (KeyError, ValueError, ProcessLookupError, PermissionError, OSError):
        return None
    if "wf-recorder" not in command:
        return None
    return {**data, "pid": pid}


def record_start(args, ctx) -> Result:
    if not command_exists("wf-recorder"):
        return unavailable("wf-recorder", "wf-recorder")
    current = recording_state()
    if current:
        return Result(EXIT_ERROR, current, f"Já existe uma gravação em andamento, PID {current['pid']}.")
    # No wf-recorder 0.5.0, a captura padrão só processa quadros quando a tela
    # muda. Nesse modo, o processo não encerrou após SIGINT enquanto a tela
    # permanecia estática, e o arquivo ficou com duração 0. Com --no-damage,
    # os quadros são contínuos e o SIGINT encerrou o processo com código 0,
    # deixando um MP4 com duração válida.
    argv = ["wf-recorder", "--no-damage"]
    geometry = args.geometry
    if geometry and not GEOMETRY.fullmatch(geometry):
        return Result(EXIT_USAGE, message="Geometria inválida. Use o formato 'x,y LxA'.")
    if args.region and not geometry:
        if ctx.dry_run:
            geometry = None
        else:
            geometry, error = select_region(max(ctx.timeout, 120))
            if geometry is None:
                return Result(EXIT_ERROR, message=f"Gravação não iniciada: {error}.")
    if geometry:
        argv += ["-g", geometry]
    if args.monitor:
        names = {item.get("name") for item in monitors()}
        if names and args.monitor not in names:
            return Result(EXIT_USAGE, {"monitors": sorted(names)}, f"Monitor desconhecido: {args.monitor}")
        argv += ["-o", args.monitor]
    settings = config().get("recordings") or {}
    if args.audio_device:
        argv.append(f"--audio={args.audio_device}")
    elif args.audio or settings.get("audio"):
        argv.append("--audio")
    container = str(settings.get("container") or "mp4")
    destination = target_file("recordings", args.output, container)
    argv += ["-f", str(destination)]
    data = {"command": argv, "file": str(destination), "region_selection": bool(args.region and not geometry)}
    if ctx.dry_run:
        return Result(EXIT_OK, data, "Dry-run: a gravação não foi iniciada.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    paths.ensure_private_dir(paths.rice_runtime())
    log_file = paths.rice_state() / "screenshots" / "wf-recorder.log"
    paths.ensure_private_dir(log_file.parent)
    def restore_signals() -> None:
        # O wf-recorder encerra a gravação ao receber SIGINT. Um processo
        # iniciado em segundo plano pode herdar SIGINT ignorado.
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)

    with log_file.open("ab") as log:
        log.write(f"\n--- início {datetime.now().isoformat()} {destination} ---\n".encode())
        log.flush()
        process = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
            preexec_fn=restore_signals,
        )
    time.sleep(0.5)
    if process.poll() is not None:
        tail = log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-5:]
        return Result(EXIT_ERROR, {**data, "exit_code": process.returncode, "log": tail}, "O wf-recorder encerrou logo após iniciar.")
    state = {"pid": process.pid, "file": str(destination), "started_at": datetime.now().isoformat(), "command": argv}
    write_json(recording_state_path(), state)
    return Result(EXIT_OK, state, f"Gravação iniciada, PID {process.pid}. Encerre com: rice screenshots record stop")


def recording_output(output: Path) -> dict:
    details = {
        "file": str(output),
        "exists": output.is_file(),
        "bytes": output.stat().st_size if output.is_file() else 0,
        "duration_seconds": None,
        "playable": False,
    }
    if not output.is_file() or output.stat().st_size == 0:
        return details
    if not command_exists("ffprobe"):
        details["playable"] = None
        details["validation"] = "ffprobe indisponível; a duração do arquivo não foi verificada"
        return details
    probe = run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
        timeout=15,
    )
    try:
        duration = float(probe.stdout.strip())
    except ValueError:
        duration = 0.0
    details["duration_seconds"] = duration if probe.ok else None
    details["playable"] = probe.ok and duration > 0
    return details


def recording_result(output: Path) -> Result:
    details = recording_output(output)
    if not details["exists"] or details["bytes"] == 0:
        return Result(EXIT_ERROR, details, f"A gravação foi encerrada, mas o arquivo não foi gerado: {output}")
    if details["playable"] is False:
        return Result(EXIT_ERROR, details, f"A gravação foi encerrada, mas {output} não contém um vídeo com duração válida.")
    return Result(EXIT_OK, details, f"Gravação encerrada: {output}")


def record_stop(ctx) -> Result:
    current = recording_state()
    if not current:
        stale = read_json(recording_state_path(), None)
        if isinstance(stale, dict) and stale.get("file"):
            if ctx.dry_run:
                return Result(EXIT_OK, stale, "Dry-run: o registro de uma gravação encerrada seria verificado.")
            recording_state_path().unlink(missing_ok=True)
            result = recording_result(Path(str(stale["file"])))
            if result.ok:
                result.message = f"O processo de gravação já havia terminado. Arquivo: {stale['file']}"
            return result
        if recording_state_path().exists():
            recording_state_path().unlink()
        return Result(EXIT_UNAVAILABLE, {"recording": False}, "Nenhuma gravação iniciada pelo RICE está em andamento.")
    if ctx.dry_run:
        return Result(EXIT_OK, current, "Dry-run: a gravação continuaria em andamento.")
    os.kill(current["pid"], signal.SIGINT)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            os.kill(current["pid"], 0)
        except ProcessLookupError:
            break
        # Um processo zumbi ainda responde ao sinal 0.
        try:
            stat = Path(f"/proc/{current['pid']}/stat").read_text().split()
            if len(stat) > 2 and stat[2] == "Z":
                break
        except OSError:
            break
        time.sleep(0.2)
    else:
        return Result(EXIT_ERROR, current, "A gravação não encerrou após SIGINT. O processo foi mantido para não corromper o arquivo.")
    recording_state_path().unlink(missing_ok=True)
    return recording_result(Path(current["file"]))


def list_files() -> Result:
    directory = output_directory("screenshots")
    files = []
    if directory.is_dir():
        for path in sorted(directory.glob("rice-*"), key=lambda item: item.stat().st_mtime, reverse=True):
            if path.is_file():
                files.append({"file": str(path), "bytes": path.stat().st_size})
    return Result(EXIT_OK, {"directory": str(directory), "files": files[:50]}, f"{len(files)} captura(s) do RICE em {directory}.")


def status() -> Result:
    data = {
        "tools": {tool: command_exists(tool) for tool in ("grim", "slurp", "wl-copy", "wf-recorder")},
        "screenshots_directory": str(output_directory("screenshots")),
        "recordings_directory": str(output_directory("recordings")),
        "recording": recording_state(),
        "monitors": [item.get("name") for item in monitors()],
        "wayland": bool(os.environ.get("WAYLAND_DISPLAY")),
    }
    return Result(EXIT_OK, data, "Estado das capturas de tela.")


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    if action in {"capture", "full", "region", "clipboard", "window", "monitor"}:
        mode = "region" if action == "capture" else action
        return capture(args, ctx, mode)
    if action == "status":
        return status()
    if action == "list":
        return list_files()
    if action == "record":
        record_action = getattr(args, "record_action", None) or "status"
        if record_action == "start":
            return record_start(args, ctx)
        if record_action == "stop":
            return record_stop(ctx)
        current = recording_state()
        return Result(EXIT_OK, {"recording": current is not None, "state": current},
                      "Gravação em andamento." if current else "Nenhuma gravação em andamento.")
    return Result(EXIT_USAGE, message=f"Ação desconhecida: {action}")


def checks(ctx) -> list[dict]:
    items = []
    for tool, package, required in (("grim", "grim", True), ("slurp", "slurp", True), ("wl-copy", "wl-clipboard", False), ("wf-recorder", "wf-recorder", False)):
        present = command_exists(tool)
        status_name = "OK" if present else ("ERROR" if required else "NOT_AVAILABLE")
        items.append(doctor_item(MODULE, tool, status_name, f"{tool} disponível" if present else f"{tool} ausente; pacote {package}"))
    directory = output_directory("screenshots")
    items.append(doctor_item(MODULE, "Diretório de capturas", "OK" if directory.is_dir() else "WARNING",
                             str(directory) + ("" if directory.is_dir() else " ainda não existe; será criado na primeira captura")))
    items.append(doctor_item(MODULE, "Gravação", "OK", "em andamento" if recording_state() else "nenhuma gravação em andamento"))
    items.append(doctor_item(MODULE, "Captura interativa", "NOT_TESTED", "a seleção de região pelo slurp depende de interação e não é executada pelo diagnóstico"))
    return items
