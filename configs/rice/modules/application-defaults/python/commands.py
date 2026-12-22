"""Aplicativos padrão pelas associações MIME do XDG."""

from __future__ import annotations

import configparser
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
from rice_core.state.store import append_jsonl, read_jsonl  # noqa: E402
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

MODULE = "application-defaults"
CATEGORIES = MODULE_DIR / "config" / "categories.yaml"
MIME = re.compile(r"^[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+$")
DESKTOP = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*\.desktop$")


def register(sub) -> None:
    defaults = sub.add_parser("defaults", help="aplicativos padrão e associações MIME")
    actions = defaults.add_subparsers(dest="action")
    actions.add_parser("status", help="aplicativos padrão por categoria")
    actions.add_parser("list", help="lista as associações do usuário")
    get = actions.add_parser("get", help="consulta o aplicativo padrão de um tipo MIME")
    get.add_argument("mime")
    set_default = actions.add_parser("set", help="define o aplicativo padrão; exige confirmação")
    set_default.add_argument("mime")
    set_default.add_argument("desktop", help="arquivo .desktop, por exemplo kitty.desktop")
    candidates = actions.add_parser("candidates", help="aplicativos instalados que declaram um tipo MIME")
    candidates.add_argument("mime")
    terminal = actions.add_parser("terminal", help="terminal padrão em xdg-terminals.list")
    terminal.add_argument("desktop", nargs="?")
    actions.add_parser("history", help="alterações feitas pelo RICE")
    restore = actions.add_parser("restore", help="restaura um backup de mimeapps.list feito pelo RICE")
    restore.add_argument("backup", nargs="?", help="arquivo de backup; padrão: o mais recente")


def categories() -> dict:
    data = yaml.safe_load(CATEGORIES.read_text(encoding="utf-8")) or {}
    return data.get("categories") or {}


def mimeapps_path() -> Path:
    return paths.config_home() / "mimeapps.list"


def terminals_path() -> Path:
    return paths.config_home() / "xdg-terminals.list"


def backup_dir() -> Path:
    return paths.ensure_private_dir(paths.rice_state() / "application-defaults" / "backups")


def history_path() -> Path:
    return paths.rice_state() / "application-defaults" / "history.jsonl"


def desktop_dirs() -> list[Path]:
    dirs = [paths.data_home() / "applications", Path("/usr/local/share/applications"), Path("/usr/share/applications")]
    for base in (paths.data_home() / "flatpak/exports/share/applications", Path("/var/lib/flatpak/exports/share/applications")):
        dirs.append(base)
    return dirs


def find_desktop(name: str) -> Path | None:
    for directory in desktop_dirs():
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def desktop_name(path: Path) -> str | None:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(path, encoding="utf-8")
        return parser.get("Desktop Entry", "Name", fallback=None)
    except (configparser.Error, OSError):
        return None


def query(mime: str) -> str | None:
    result = run(["xdg-mime", "query", "default", mime], timeout=5)
    value = result.stdout.strip()
    return value or None


def terminal_default() -> list[str]:
    path = terminals_path()
    if not path.is_file():
        return []
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]


def status() -> Result:
    if not command_exists("xdg-mime"):
        return unavailable("xdg-mime", "xdg-utils")
    result = {}
    for key, category in categories().items():
        if category.get("source") == "xdg-terminals.list":
            entries = terminal_default()
            result[key] = {
                "title": category.get("title"),
                "file": str(terminals_path()),
                "entries": entries,
                "default": entries[0] if entries else None,
            }
            continue
        associations = {}
        for mime in category.get("mime_types") or []:
            desktop = query(mime)
            path = find_desktop(desktop) if desktop else None
            associations[mime] = {
                "desktop": desktop,
                "name": desktop_name(path) if path else None,
                "installed": bool(path) if desktop else None,
            }
        result[key] = {"title": category.get("title"), "associations": associations}
    browser = None
    if command_exists("xdg-settings"):
        setting = run(["xdg-settings", "get", "default-web-browser"], timeout=5)
        browser = setting.stdout.strip() if setting.ok else None
    return Result(EXIT_OK, {"categories": result, "xdg_settings_browser": browser, "mimeapps": str(mimeapps_path())}, "Aplicativos padrão.")


def list_user() -> Result:
    path = mimeapps_path()
    if not path.is_file():
        return Result(EXIT_OK, {"file": str(path), "defaults": {}}, "Não existe mimeapps.list do usuário.")
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    defaults = dict(parser.items("Default Applications")) if parser.has_section("Default Applications") else {}
    return Result(EXIT_OK, {"file": str(path), "defaults": defaults}, f"{len(defaults)} associação(ões) padrão do usuário.")


def save_backup(path: Path) -> str | None:
    if not path.is_file():
        marker = backup_dir() / f"{path.name}.{time.strftime('%Y%m%d-%H%M%S')}.absent"
        marker.write_text("absent\n", encoding="utf-8")
        return str(marker)
    target = backup_dir() / f"{path.name}.{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy2(path, target)
    return str(target)


def set_mime(mime: str, desktop: str, ctx) -> Result:
    if not MIME.fullmatch(mime):
        return Result(EXIT_USAGE, message=f"Tipo MIME inválido: {mime}")
    if not DESKTOP.fullmatch(desktop):
        return Result(EXIT_USAGE, message="Informe o nome de um arquivo .desktop.")
    if not command_exists("xdg-mime"):
        return unavailable("xdg-mime", "xdg-utils")
    location = find_desktop(desktop)
    if location is None:
        return Result(EXIT_ERROR, {"desktop": desktop}, f"O aplicativo {desktop} não foi encontrado entre os arquivos .desktop instalados.")
    current = query(mime)
    data = {"mime": mime, "current": current, "requested": desktop, "desktop_file": str(location)}
    if current == desktop:
        return Result(EXIT_OK, data, f"{mime} já usa {desktop}.")
    if ctx.dry_run:
        return Result(EXIT_OK, data, "Dry-run: a associação não foi alterada.")
    if not confirm(f"Alterar {mime} de {current or 'nenhum'} para {desktop}?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, data, "Alteração cancelada; confirme com --yes.")
    backup = save_backup(mimeapps_path())
    result = run(["xdg-mime", "default", desktop, mime], timeout=10)
    after = query(mime)
    append_jsonl(history_path(), {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mime": mime,
        "before": current,
        "requested": desktop,
        "after": after,
        "backup": backup,
    })
    data.update({"after": after, "backup": backup})
    if not result.ok or after != desktop:
        return Result(EXIT_ERROR, data, f"A associação não ficou como solicitado. Valor atual: {after or 'nenhum'}. Backup: {backup}")
    return Result(EXIT_OK, data, f"{mime} agora usa {desktop}. Backup: {backup}")


def candidates(mime: str) -> Result:
    if not MIME.fullmatch(mime):
        return Result(EXIT_USAGE, message=f"Tipo MIME inválido: {mime}")
    found = []
    seen = set()
    for directory in desktop_dirs():
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            if path.name in seen:
                continue
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding="utf-8")
            except (configparser.Error, OSError):
                continue
            types = parser.get("Desktop Entry", "MimeType", fallback="")
            if mime in [item for item in types.split(";") if item]:
                seen.add(path.name)
                found.append({"desktop": path.name, "name": parser.get("Desktop Entry", "Name", fallback=None), "file": str(path)})
    return Result(EXIT_OK, {"mime": mime, "candidates": found, "current": query(mime) if command_exists("xdg-mime") else None},
                  f"{len(found)} aplicativo(s) declaram {mime}.")


def terminal(desktop: str | None, ctx) -> Result:
    current = terminal_default()
    if desktop is None:
        return Result(EXIT_OK, {"file": str(terminals_path()), "entries": current, "default": current[0] if current else None})
    if not DESKTOP.fullmatch(desktop):
        return Result(EXIT_USAGE, message="Informe o nome de um arquivo .desktop.")
    if find_desktop(desktop) is None:
        return Result(EXIT_ERROR, message=f"O aplicativo {desktop} não foi encontrado.")
    data = {"current": current, "requested": desktop, "file": str(terminals_path())}
    if current and current[0] == desktop:
        return Result(EXIT_OK, data, f"O terminal padrão já é {desktop}.")
    if ctx.dry_run:
        return Result(EXIT_OK, data, "Dry-run: o terminal padrão não foi alterado.")
    if not confirm(f"Definir {desktop} como terminal padrão?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, data, "Alteração cancelada; confirme com --yes.")
    backup = save_backup(terminals_path())
    remaining = [item for item in current if item != desktop]
    terminals_path().parent.mkdir(parents=True, exist_ok=True)
    terminals_path().write_text("\n".join([desktop, *remaining]) + "\n", encoding="utf-8")
    append_jsonl(history_path(), {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "terminal_before": current, "requested": desktop, "backup": backup})
    return Result(EXIT_OK, {**data, "after": terminal_default(), "backup": backup}, f"Terminal padrão definido como {desktop}. Backup: {backup}")


def restore(name: str | None, ctx) -> Result:
    directory = backup_dir()
    backups = sorted([item for item in directory.iterdir() if item.name.startswith("mimeapps.list")], key=lambda item: item.stat().st_mtime)
    if name:
        selected = directory / Path(name).name
        if not selected.is_file():
            return Result(EXIT_ERROR, message=f"Backup não encontrado: {name}")
    elif backups:
        selected = backups[-1]
    else:
        return Result(EXIT_UNAVAILABLE, message="Nenhum backup de mimeapps.list foi criado pelo RICE.")
    target = mimeapps_path()
    if ctx.dry_run:
        return Result(EXIT_OK, {"backup": str(selected), "target": str(target)}, "Dry-run: nada foi restaurado.")
    if not confirm(f"Restaurar {target} a partir de {selected.name}?", assume_yes=ctx.yes):
        return Result(EXIT_CONFIRMATION, message="Restauração cancelada; confirme com --yes.")
    safety = save_backup(target)
    if selected.name.endswith(".absent"):
        if target.exists():
            target.unlink()
    else:
        shutil.copy2(selected, target)
    return Result(EXIT_OK, {"restored_from": str(selected), "safety_backup": safety}, f"{target} restaurado.")


def handle(args, ctx) -> Result:
    action = getattr(args, "action", None) or "status"
    if action == "status":
        return status()
    if action == "list":
        return list_user()
    if action == "get":
        if not MIME.fullmatch(args.mime):
            return Result(EXIT_USAGE, message=f"Tipo MIME inválido: {args.mime}")
        desktop = query(args.mime)
        return Result(EXIT_OK, {"mime": args.mime, "desktop": desktop})
    if action == "set":
        return set_mime(args.mime, args.desktop, ctx)
    if action == "candidates":
        return candidates(args.mime)
    if action == "terminal":
        return terminal(args.desktop, ctx)
    if action == "history":
        records = read_jsonl(history_path())
        return Result(EXIT_OK, records, f"{len(records)} alteração(ões) registrada(s).")
    if action == "restore":
        return restore(args.backup, ctx)
    return Result(EXIT_USAGE, message=f"Ação desconhecida: {action}")


def checks(ctx) -> list[dict]:
    items = [doctor_item(MODULE, "xdg-mime", "OK" if command_exists("xdg-mime") else "ERROR",
                         "xdg-mime disponível" if command_exists("xdg-mime") else "xdg-mime ausente; pacote xdg-utils")]
    if command_exists("xdg-mime"):
        missing = []
        for mime in ("x-scheme-handler/http", "text/plain", "application/pdf", "image/png", "video/mp4"):
            desktop = query(mime)
            if not desktop:
                missing.append(f"{mime}: sem aplicativo padrão")
            elif find_desktop(desktop) is None:
                missing.append(f"{mime}: {desktop} não encontrado")
        items.append(doctor_item(MODULE, "Associações principais", "OK" if not missing else "WARNING",
                                 "; ".join(missing) if missing else "navegador, editor, PDF, imagens e vídeo apontam para aplicativos instalados"))
    entries = terminal_default()
    items.append(doctor_item(MODULE, "Terminal padrão", "OK" if entries else "WARNING",
                             ", ".join(entries) if entries else f"{terminals_path()} não define um terminal"))
    return items
