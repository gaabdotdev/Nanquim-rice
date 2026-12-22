"""Área de transferência com wl-clipboard e histórico opcional do cliphist."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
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
    unavailable,
)

MODULE = "clipboard"
STORE = MODULE_DIR / "scripts" / "store.sh"


def register(sub) -> None:
    clipboard = sub.add_parser("clipboard", help="área de transferência e histórico")
    actions = clipboard.add_subparsers(dest="action")
    actions.add_parser("status", help="disponibilidade, histórico e captura")
    copy = actions.add_parser("copy", help="copia a entrada padrão para a área de transferência")
    copy.add_argument("--primary", action="store_true", help="usa a seleção primária")
    paste = actions.add_parser("paste", help="mostra o conteúdo atual da área de transferência")
    paste.add_argument("--primary", action="store_true", help="usa a seleção primária")
    actions.add_parser("types", help="lista os tipos MIME disponíveis")
    history = actions.add_parser("history", help="lista o histórico do cliphist")
    history.add_argument("--limit", type=int, default=20)
    history.add_argument("--show-content", action="store_true", help="mostra a prévia do conteúdo")
    search = actions.add_parser("search", help="busca no histórico")
    search.add_argument("query")
    search.add_argument("--show-content", action="store_true", help="mostra a prévia do conteúdo")
    decode = actions.add_parser("decode", help="copia um item do histórico para a área de transferência")
    decode.add_argument("id")
    clear = actions.add_parser("clear", help="apaga o histórico; exige confirmação")
    clear.add_argument("--clipboard", action="store_true", help="limpa também o conteúdo atual")
    actions.add_parser("pause", help="pausa a captura do histórico feita pelo RICE")
    actions.add_parser("resume", help="retoma a captura do histórico feita pelo RICE")
    enable = actions.add_parser("enable", help="habilita o histórico")
    enable.add_argument("--disable", action="store_true", help="desabilita o histórico")
    actions.add_parser("disable", help="desabilita o histórico")
    watch = actions.add_parser("watch", help="controla o observador de histórico iniciado pelo RICE")
    watch.add_argument("watch_action", choices=["start", "stop", "status"])
    selection = actions.add_parser("selection", help="consulta a seleção primária sem alterar o histórico")
    selection.add_argument("--show-content", action="store_true")


def state_path() -> Path:
    return paths.rice_state() / "clipboard" / "state.json"


def load_state() -> dict:
    data = read_json(state_path(), {})
    return data if isinstance(data, dict) else {}


def save_state(data: dict) -> None:
    paths.ensure_private_dir(state_path().parent)
    write_json(state_path(), data)
    try:
        state_path().chmod(0o600)
    except OSError:
        pass


def config() -> dict:
    deployed = paths.rice_config() / "clipboard.yaml"
    source = deployed if deployed.is_file() else MODULE_DIR / "config" / "clipboard.yaml"
    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        data = {}
    return data if isinstance(data, dict) else {}


def history_enabled() -> bool:
    state = load_state()
    if "history_enabled" in state:
        return bool(state["history_enabled"])
    return bool((config().get("history") or {}).get("enabled", True))


def preview_length() -> int:
    try:
        return max(10, int((config().get("history") or {}).get("preview_length", 80)))
    except (TypeError, ValueError):
        return 80


def pid_path() -> Path:
    return paths.rice_runtime() / "clipboard-watch.json"


def read_watchers() -> list[dict]:
    data = read_json(pid_path(), [])
    return data if isinstance(data, list) else []


def process_cmdline(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
    except OSError:
        return ""


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError, OSError):
        return False
    return True


def managed_watchers() -> list[dict]:
    active = []
    for item in read_watchers():
        try:
            pid = int(item.get("pid"))
        except (TypeError, ValueError):
            continue
        command = process_cmdline(pid)
        if alive(pid) and "wl-paste" in command and "store.sh" in command:
            active.append({**item, "pid": pid, "command": command})
    return active


def external_watchers() -> list[dict]:
    managed = {item["pid"] for item in managed_watchers()}
    found = []
    proc = Path("/proc")
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid in managed:
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
        except OSError:
            continue
        command = process_cmdline(pid)
        if command.startswith("wl-paste") and "--watch" in command:
            found.append({"pid": pid, "command": command, "managed_by_rice": False})
    return found


def database_info() -> dict:
    database = paths.cache_home() / "cliphist" / "db"
    if not database.exists():
        return {"path": str(database), "exists": False}
    stat = database.stat()
    parent_mode = database.parent.stat().st_mode & 0o777
    return {
        "path": str(database),
        "exists": True,
        "size_bytes": stat.st_size,
        "mode": oct(stat.st_mode & 0o777),
        "directory_mode": oct(parent_mode),
    }


def cliphist_entries() -> tuple[list[dict] | None, str]:
    if not command_exists("cliphist"):
        return None, "cliphist não está instalado"
    result = run(["cliphist", "list"], timeout=10)
    if not result.ok:
        return None, (result.stderr or result.stdout).strip() or "cliphist list falhou"
    entries = []
    for line in result.stdout.splitlines():
        identifier, separator, preview = line.partition("\t")
        if not separator or not identifier.strip().isdigit():
            continue
        entries.append({"id": identifier.strip(), "preview": preview})
    return entries, ""


def present_entries(entries: list[dict], *, show_content: bool, limit: int | None = None) -> list[dict]:
    selected = entries if limit is None else entries[: max(0, limit)]
    output = []
    length = preview_length()
    for item in selected:
        preview = item["preview"]
        row = {"id": item["id"], "length": len(preview)}
        if preview.startswith("[[ binary data"):
            row["kind"] = "binary"
        else:
            row["kind"] = "text"
        if show_content:
            row["preview"] = preview if len(preview) <= length else preview[:length] + "…"
        output.append(row)
    return output


def wayland_available() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY")) and (paths.runtime_dir() / os.environ.get("WAYLAND_DISPLAY", "")).exists()


def status() -> Result:
    state = load_state()
    entries, error = cliphist_entries()
    data = {
        "wayland": wayland_available(),
        "wl_copy": command_exists("wl-copy"),
        "wl_paste": command_exists("wl-paste"),
        "cliphist": command_exists("cliphist"),
        "history_enabled": history_enabled(),
        "paused": bool(state.get("paused", False)),
        "history_items": None if entries is None else len(entries),
        "history_error": error or None,
        "database": database_info(),
        "rice_watchers": managed_watchers(),
        "external_watchers": external_watchers(),
        "external_delivery": False,
    }
    if not data["wl_copy"] or not data["wl_paste"]:
        return Result(EXIT_UNAVAILABLE, data, "wl-clipboard não está disponível.")
    return Result(EXIT_OK, data, "Estado da área de transferência.")


def copy(ctx, primary: bool) -> Result:
    if not command_exists("wl-copy"):
        return unavailable("wl-copy", "wl-clipboard")
    if sys.stdin.isatty():
        return Result(EXIT_USAGE, message="Envie o conteúdo pela entrada padrão, por exemplo: printf '%s' texto | rice clipboard copy")
    content = sys.stdin.buffer.read()
    if ctx.dry_run:
        return Result(EXIT_OK, {"bytes": len(content), "primary": primary}, "Dry-run: o conteúdo não foi copiado.")
    argv = ["wl-copy"]
    if primary:
        argv.append("--primary")
    completed = subprocess.run(argv, input=content, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=ctx.timeout, check=False)
    if completed.returncode != 0:
        return Result(EXIT_ERROR, {"exit_code": completed.returncode}, "Não foi possível copiar: " + completed.stderr.decode(errors="replace").strip())
    return Result(EXIT_OK, {"bytes": len(content), "primary": primary}, "Conteúdo copiado para a área de transferência.")


def paste(primary: bool, *, show: bool = True) -> Result:
    if not command_exists("wl-paste"):
        return unavailable("wl-paste", "wl-clipboard")
    argv = ["wl-paste", "--no-newline"]
    if primary:
        argv.append("--primary")
    result = run(argv, timeout=5)
    if not result.ok:
        detail = (result.stderr or "").strip()
        return Result(EXIT_UNAVAILABLE, {"available": False, "primary": primary, "detail": detail}, "Não há conteúdo disponível para colar.")
    data = {"available": True, "primary": primary, "characters": len(result.stdout)}
    if show:
        data["content"] = result.stdout
    return Result(EXIT_OK, data, "")


def types() -> Result:
    if not command_exists("wl-paste"):
        return unavailable("wl-paste", "wl-clipboard")
    result = run(["wl-paste", "--list-types"], timeout=5)
    if not result.ok:
        return Result(EXIT_UNAVAILABLE, {"types": []}, "Nenhum tipo MIME disponível na área de transferência.")
    items = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return Result(EXIT_OK, {"types": items}, f"{len(items)} tipo(s) MIME.")


def history(limit: int, show_content: bool, query: str | None = None) -> Result:
    if not history_enabled():
        return Result(EXIT_UNAVAILABLE, {"history_enabled": False}, "O histórico está desabilitado. Habilite com: rice clipboard enable")
    if not command_exists("cliphist"):
        return unavailable("cliphist", "cliphist")
    entries, error = cliphist_entries()
    if entries is None:
        return Result(EXIT_ERROR, message=f"Não foi possível ler o histórico: {error}")
    total = len(entries)
    if query is not None:
        needle = query.casefold()
        entries = [item for item in entries if needle in item["preview"].casefold()]
    rows = present_entries(entries, show_content=show_content, limit=limit if query is None else None)
    data = {"total": total, "matched": len(entries), "items": rows, "content_hidden": not show_content}
    message = f"{len(rows)} item(ns)."
    if not show_content:
        message += " O conteúdo está oculto; use --show-content para ver as prévias."
    return Result(EXIT_OK, data, message)


def decode(identifier: str, ctx) -> Result:
    if not identifier.isdigit():
        return Result(EXIT_USAGE, message="O identificador do histórico precisa ser numérico.")
    if not command_exists("cliphist") or not command_exists("wl-copy"):
        return unavailable("cliphist e wl-copy", "cliphist wl-clipboard")
    if ctx.dry_run:
        return Result(EXIT_OK, {"id": identifier}, "Dry-run: o item não foi copiado.")
    decoded = subprocess.run(["cliphist", "decode"], input=f"{identifier}\n".encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)
    if decoded.returncode != 0 or not decoded.stdout:
        return Result(EXIT_ERROR, {"id": identifier}, "Item não encontrado no histórico.")
    copied = subprocess.run(["wl-copy"], input=decoded.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=10, check=False)
    if copied.returncode != 0:
        return Result(EXIT_ERROR, {"id": identifier}, "Não foi possível copiar o item.")
    return Result(EXIT_OK, {"id": identifier, "bytes": len(decoded.stdout)}, f"Item {identifier} copiado para a área de transferência.")


def clear(ctx, include_clipboard: bool) -> Result:
    if not command_exists("cliphist"):
        return unavailable("cliphist", "cliphist")
    if ctx.dry_run:
        return Result(EXIT_OK, {"would_clear_history": True, "would_clear_clipboard": include_clipboard}, "Dry-run: o histórico não foi apagado.")
    if not confirm("Apagar todo o histórico da área de transferência?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, message="Limpeza cancelada; confirme com --yes.")
    database = paths.cache_home() / "cliphist" / "db"
    backup = None
    if database.is_file():
        backup_dir = paths.ensure_private_dir(paths.rice_state() / "clipboard" / "backups")
        backup = backup_dir / f"cliphist-db-{time.strftime('%Y%m%d-%H%M%S')}"
        backup.write_bytes(database.read_bytes())
        backup.chmod(0o600)
    result = run(["cliphist", "wipe"], timeout=10)
    if not result.ok:
        return Result(EXIT_ERROR, message="Não foi possível apagar o histórico: " + (result.stderr or result.stdout).strip())
    if include_clipboard and command_exists("wl-copy"):
        run(["wl-copy", "--clear"], timeout=5)
    return Result(EXIT_OK, {"cleared": True, "backup": str(backup) if backup else None, "clipboard_cleared": include_clipboard},
                  "Histórico apagado." + (f" Cópia anterior: {backup}" if backup else ""))


def set_flag(**changes) -> dict:
    state = load_state()
    state.update(changes)
    state["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    save_state(state)
    return state


def watch(action: str, ctx) -> Result:
    active = managed_watchers()
    if action == "status":
        return Result(EXIT_OK, {"rice_watchers": active, "external_watchers": external_watchers()}, "Estado do observador.")
    if action == "stop":
        if ctx.dry_run:
            return Result(EXIT_OK, {"would_stop": [item["pid"] for item in active]}, "Dry-run: nenhum processo foi encerrado.")
        stopped = []
        for item in active:
            try:
                os.killpg(item["pid"], signal.SIGTERM)
            except ProcessLookupError:
                continue
            except PermissionError:
                os.kill(item["pid"], signal.SIGTERM)
            stopped.append(item["pid"])
        paths.ensure_private_dir(paths.rice_runtime())
        write_json(pid_path(), [])
        return Result(EXIT_OK, {"stopped": stopped, "external_watchers_untouched": external_watchers()},
                      f"{len(stopped)} observador(es) do RICE encerrado(s). Observadores externos não foram alterados.")

    if not history_enabled():
        return Result(EXIT_UNAVAILABLE, message="O histórico está desabilitado; o observador não foi iniciado.")
    if load_state().get("paused"):
        return Result(EXIT_UNAVAILABLE, message="A captura está pausada; execute rice clipboard resume antes de iniciar o observador.")
    if active:
        return Result(EXIT_OK, {"rice_watchers": active}, "O observador do RICE já está em execução.")
    for tool, package in (("wl-paste", "wl-clipboard"), ("cliphist", "cliphist")):
        if not command_exists(tool):
            return unavailable(tool, package)
    if not wayland_available():
        return Result(EXIT_UNAVAILABLE, message="Sessão Wayland indisponível; o observador não foi iniciado.")
    include_images = bool((config().get("history") or {}).get("include_images", False))
    commands = [["wl-paste", "--type", "text", "--watch", str(STORE)]]
    if include_images:
        commands.append(["wl-paste", "--type", "image/png", "--watch", str(STORE)])
    if ctx.dry_run:
        return Result(EXIT_OK, {"commands": commands}, "Dry-run: o observador não foi iniciado.")
    paths.ensure_private_dir(paths.rice_runtime())
    started = []
    for argv in commands:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        started.append({"pid": process.pid, "command": " ".join(argv), "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    write_json(pid_path(), started)
    try:
        pid_path().chmod(0o600)
    except OSError:
        pass
    return Result(EXIT_OK, {"rice_watchers": started}, "Observador de histórico iniciado pelo RICE.")


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    if action == "status":
        return status()
    if action == "copy":
        return copy(ctx, args.primary)
    if action == "paste":
        return paste(args.primary)
    if action == "types":
        return types()
    if action == "history":
        if args.limit < 1:
            return Result(EXIT_USAGE, message="--limit precisa ser maior que zero.")
        return history(args.limit, args.show_content)
    if action == "search":
        if not args.query:
            return Result(EXIT_USAGE, message="Informe o texto a buscar.")
        return history(0, args.show_content, args.query)
    if action == "decode":
        return decode(args.id, ctx)
    if action == "clear":
        return clear(ctx, args.clipboard)
    if action == "pause":
        state = set_flag(paused=True)
        return Result(EXIT_OK, {"paused": True, "external_watchers": external_watchers()},
                      "Captura do histórico pelo RICE pausada. Observadores que não passam pelo script do RICE não são controlados por esta pausa.")
    if action == "resume":
        set_flag(paused=False)
        return Result(EXIT_OK, {"paused": False}, "Captura do histórico pelo RICE retomada.")
    if action in {"enable", "disable"}:
        enabled = action == "enable" and not getattr(args, "disable", False)
        set_flag(history_enabled=enabled)
        return Result(EXIT_OK, {"history_enabled": enabled}, "Histórico habilitado." if enabled else "Histórico desabilitado. Novos itens não serão gravados pelo observador do RICE.")
    if action == "watch":
        return watch(args.watch_action, ctx)
    if action == "selection":
        return paste(True, show=args.show_content)
    return Result(EXIT_USAGE, message=f"Ação desconhecida: {action}")


def checks(ctx) -> list[dict]:
    items = []
    for tool, package in (("wl-copy", "wl-clipboard"), ("wl-paste", "wl-clipboard")):
        items.append(doctor_item(MODULE, tool, "OK" if command_exists(tool) else "ERROR",
                                 f"{tool} disponível" if command_exists(tool) else f"{tool} ausente; pacote {package}"))
    items.append(doctor_item(MODULE, "cliphist", "OK" if command_exists("cliphist") else "NOT_AVAILABLE",
                             "cliphist disponível para o histórico" if command_exists("cliphist") else "cliphist ausente; histórico indisponível"))
    items.append(doctor_item(MODULE, "Sessão Wayland", "OK" if wayland_available() else "NOT_AVAILABLE",
                             os.environ.get("WAYLAND_DISPLAY") or "WAYLAND_DISPLAY não definido"))
    database = database_info()
    if database.get("exists"):
        mode = database["mode"]
        directory_mode = database["directory_mode"]
        protected = int(directory_mode, 8) & 0o077 == 0
        items.append(doctor_item(
            MODULE,
            "Permissões do histórico",
            "OK" if protected and int(mode, 8) & 0o077 == 0 else "WARNING",
            f"{database['path']}: arquivo {mode}, diretório {directory_mode}, {database['size_bytes']} bytes",
        ))
    else:
        items.append(doctor_item(MODULE, "Banco do histórico", "OK", "banco do cliphist ainda não existe"))
    state = load_state()
    items.append(doctor_item(MODULE, "Histórico", "OK", f"habilitado={history_enabled()}, pausado={bool(state.get('paused'))}"))
    external = external_watchers()
    if external:
        items.append(doctor_item(MODULE, "Observadores externos", "WARNING",
                                 "; ".join(f"PID {item['pid']}: {item['command']}" for item in external) + ". Não foram iniciados pelo RICE e não obedecem à pausa do RICE."))
    return items
