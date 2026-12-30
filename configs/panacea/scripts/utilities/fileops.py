"""Operações de ficheiros com conflito explícito e sem sobrescrita silenciosa."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import tarfile
import zipfile
from pathlib import Path

from .detect import detect
from .runtime import UtilError, human_size, partial_path, publish, resolve_existing, unique_path, which, run


def _targets(paths: list[str]) -> list[Path]:
    if not paths:
        raise UtilError("nenhum caminho indicado", "args")
    return [resolve_existing(p) for p in paths]


def copy_paths(paths: list[str], absolute: bool = True, base: str | None = None) -> dict:
    items = _targets(paths)
    lines = []
    base_path = Path(base).resolve() if base else None
    for item in items:
        if absolute or base_path is None:
            lines.append(str(item))
        else:
            try:
                lines.append(str(item.relative_to(base_path)))
            except ValueError:
                lines.append(str(item))
    text = "\n".join(lines)
    if which("wl-copy"):
        # wl-copy fica vivo a servir o clipboard; não se espera pelo fim do processo.
        proc = subprocess.Popen(
            ["wl-copy"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
        )
        assert proc.stdin is not None
        proc.stdin.write(text)
        proc.stdin.close()
        try:
            code = proc.wait(timeout=0.4)
        except subprocess.TimeoutExpired:
            # continua vivo a servir o clipboard: a cópia foi aceite
            code = 0
        if code != 0:
            raise UtilError("não foi possível copiar para a área de transferência", "clipboard")
    return {"ok": True, "text": text, "count": len(lines)}


def reveal(path: str) -> dict:
    target = resolve_existing(path)
    folder = target if target.is_dir() else target.parent
    return {"ok": True, "directory": str(folder)}


def open_terminal(path: str) -> dict:
    target = resolve_existing(path)
    folder = target if target.is_dir() else target.parent
    term = which("kitty") or which("foot")
    if not term:
        raise UtilError("nenhum terminal encontrado", "missing-tool")
    args = [term, "--directory", str(folder)] if Path(term).name == "kitty" else [term, f"--working-directory={folder}"]
    os.spawnvp(os.P_NOWAIT, term, args)  # noqa: S606 - argv estruturado
    return {"ok": True, "directory": str(folder)}


def dir_size(path: str | list[str]) -> dict:
    paths = path if isinstance(path, list) else [path]
    targets = _targets(paths)
    total = 0
    files = 0
    dirs = 0
    for target in targets:
        if target.is_file():
            total += target.stat().st_size
            files += 1
            continue
        dirs += 1
        for root, dirnames, filenames in os.walk(target, followlinks=False):
            dirs += len(dirnames)
            for name in filenames:
                fp = Path(root) / name
                try:
                    if fp.is_symlink():
                        continue
                    total += fp.stat().st_size
                    files += 1
                except OSError:
                    continue
    return {
        "ok": True,
        "path": str(targets[0]) if len(targets) == 1 else "",
        "bytes": total,
        "size_human": human_size(total),
        "files": files,
        "dirs": dirs,
        "count": len(targets),
    }


def sha256_file(path: str) -> dict:
    target = resolve_existing(path)
    if not target.is_file():
        raise UtilError("SHA256 aplica-se a ficheiros", "args")
    digest = hashlib.sha256()
    with target.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return {"ok": True, "path": str(target), "sha256": digest.hexdigest()}


def permissions(path: str) -> dict:
    target = resolve_existing(path)
    st = target.stat()
    mode = stat.S_IMODE(st.st_mode)
    owner = ""
    group = ""
    try:
        import pwd
        import grp
        owner = pwd.getpwuid(st.st_uid).pw_name
        group = grp.getgrgid(st.st_gid).gr_name
    except Exception:
        owner = str(st.st_uid)
        group = str(st.st_gid)
    return {
        "ok": True,
        "path": str(target),
        "mode_octal": oct(mode),
        "mode_text": stat.filemode(st.st_mode),
        "owner": owner,
        "group": group,
        "uid": st.st_uid,
        "gid": st.st_gid,
    }


def chmod_path(path: str, mode: str) -> dict:
    target = resolve_existing(path)
    raw = mode.strip()
    if raw.startswith("0o"):
        raw = raw[2:]
    if not raw.isdigit() or len(raw) not in {3, 4}:
        raise UtilError("modo deve ser octal, por exemplo 644", "args")
    value = int(raw, 8)
    if value > 0o7777:
        raise UtilError("modo fora do intervalo", "args")
    os.chmod(target, value)
    return permissions(str(target))


def identify(path: str) -> dict:
    info = detect(path)
    info["ok"] = True
    info["size_human"] = human_size(info["size"])
    return info


def compress(paths: list[str], dest_dir: str | None = None, fmt: str = "zip") -> dict:
    items = _targets(paths)
    parent = Path(dest_dir).resolve() if dest_dir else items[0].parent
    if not parent.is_dir():
        raise UtilError("destino de compactação inválido", "args")
    base = items[0].stem if len(items) == 1 else "arquivo"
    if fmt not in {"zip", "tar.gz"}:
        raise UtilError("formato de compactação suportado: zip, tar.gz", "args")
    name = f"{base}.zip" if fmt == "zip" else f"{base}.tar.gz"
    dest = unique_path(parent, name)
    partial = partial_path(dest)
    try:
        if fmt == "zip":
            with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for item in items:
                    if item.is_dir():
                        for root, _, files in os.walk(item):
                            for filename in files:
                                full = Path(root) / filename
                                zf.write(full, full.relative_to(item.parent))
                    else:
                        zf.write(item, item.name)
        else:
            with tarfile.open(partial, "w:gz") as tf:
                for item in items:
                    tf.add(item, arcname=item.name)
        publish(partial, dest)
    except Exception:
        if partial.exists():
            partial.unlink()
        raise
    return {"ok": True, "path": str(dest), "size": dest.stat().st_size}


def _safe_extract_zip(src: Path, dest: Path) -> None:
    with zipfile.ZipFile(src) as zf:
        for info in zf.infolist():
            name = info.filename
            if name.startswith("/") or ".." in Path(name).parts:
                raise UtilError(f"entrada insegura no arquivo: {name}", "unsafe")
        zf.extractall(dest)


def _safe_extract_tar(src: Path, dest: Path) -> None:
    with tarfile.open(src, "r:*") as tf:
        for member in tf.getmembers():
            member_path = dest / member.name
            if not str(member_path.resolve()).startswith(str(dest.resolve())):
                raise UtilError(f"entrada insegura no arquivo: {member.name}", "unsafe")
        try:
            tf.extractall(dest, filter="data")
        except TypeError:
            tf.extractall(dest)


def extract(path: str, dest_dir: str | None = None) -> dict:
    src = resolve_existing(path)
    info = detect(src)
    if info["kind"] != "archive" and info["format"] not in {"zip", "tar", "gz", "tar.gz", "docx", "odt"}:
        # docx/odt são zip, mas extrair como arquivo genérico não é o fluxo pedido
        if info["signature"] not in {"zip", "tar", "gzip"}:
            raise UtilError("ficheiro não é um arquivo compactado suportado", "args")
    parent = Path(dest_dir).resolve() if dest_dir else src.parent
    folder = unique_path(parent, src.name.split(".")[0] or "extraido")
    folder.mkdir(parents=True, exist_ok=False)
    try:
        if info["signature"] == "zip" or info["format"] == "zip":
            _safe_extract_zip(src, folder)
        elif info["signature"] in {"tar", "gzip"} or info["format"] in {"tar", "gz", "tar.gz"}:
            if info["format"] == "gz" and not src.name.lower().endswith((".tar.gz", ".tgz")):
                import gzip
                out = folder / src.stem
                with gzip.open(src, "rb") as inn, out.open("wb") as outfh:
                    shutil.copyfileobj(inn, outfh)
            else:
                _safe_extract_tar(src, folder)
        else:
            raise UtilError("não foi possível extrair este formato", "args")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {"ok": True, "path": str(folder)}


def batch_rename(paths: list[str], pattern: str, start: int = 1) -> dict:
    """Renomeia em lote. pattern usa {n} e {ext}. Nunca sobrescreve."""
    items = _targets(paths)
    if "{n}" not in pattern:
        raise UtilError("o padrão precisa de {n}", "args")
    planned = []
    for i, item in enumerate(items):
        ext = item.suffix.lstrip(".")
        name = pattern.replace("{n}", str(start + i)).replace("{ext}", ext).replace("{name}", item.stem)
        if "/" in name or name in {".", ".."}:
            raise UtilError("nome inválido no padrão", "args")
        dest = item.with_name(name if "." in name or not ext else f"{name}.{ext}")
        planned.append((item, dest))
    dests = [d for _, d in planned]
    if len(set(dests)) != len(dests):
        raise UtilError("o padrão gera nomes repetidos", "conflict")
    for src, dest in planned:
        if dest.exists() and dest != src:
            raise UtilError(f"já existe: {dest.name}", "conflict")
    # duas fases para evitar colisão entre origens
    temps = []
    for i, (src, dest) in enumerate(planned):
        tmp = src.with_name(f".panacea-rename-{os.getpid()}-{i}")
        src.rename(tmp)
        temps.append((tmp, dest, src))
    done = []
    try:
        for tmp, dest, original in temps:
            tmp.rename(dest)
            done.append({"from": str(original), "to": str(dest)})
    except Exception as exc:
        raise UtilError(f"renomeação interrompida: {exc}", "interrupted") from exc
    return {"ok": True, "renamed": done}


def trash(paths: list[str]) -> dict:
    items = _targets(paths)
    if not which("gio"):
        raise UtilError("gio não está disponível para a lixeira", "missing-tool")
    for item in items:
        proc = run(["gio", "trash", str(item)], timeout=30)
        if proc.returncode != 0:
            raise UtilError((proc.stderr or "falha ao mover para a lixeira").strip(), "trash")
    return {"ok": True, "count": len(items)}
