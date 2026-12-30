"""Identificação de ficheiros por assinatura, MIME e extensão."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

from .runtime import UtilError, resolve_existing, run, which

# Assinaturas curtas. A extensão sozinha nunca decide.
_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"GIF87a", "image/gif", "gif"),
    (b"GIF89a", "image/gif", "gif"),
    (b"RIFF", "image/webp", "webp"),  # confirmado abaixo
    (b"%PDF", "application/pdf", "pdf"),
    (b"PK\x03\x04", "application/zip", "zip"),
    (b"\x1f\x8b", "application/gzip", "gz"),
    (b"ustar", "application/x-tar", "tar"),
    (b"{\\rtf", "application/rtf", "rtf"),
    (b"BM", "image/bmp", "bmp"),
)

_EXT_KIND = {
    "png": ("image", "image/png"),
    "jpg": ("image", "image/jpeg"),
    "jpeg": ("image", "image/jpeg"),
    "webp": ("image", "image/webp"),
    "avif": ("image", "image/avif"),
    "gif": ("image", "image/gif"),
    "svg": ("image", "image/svg+xml"),
    "bmp": ("image", "image/bmp"),
    "pdf": ("document", "application/pdf"),
    "docx": ("document", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "odt": ("document", "application/vnd.oasis.opendocument.text"),
    "rtf": ("document", "application/rtf"),
    "txt": ("text", "text/plain"),
    "md": ("text", "text/markdown"),
    "markdown": ("text", "text/markdown"),
    "html": ("text", "text/html"),
    "htm": ("text", "text/html"),
    "css": ("text", "text/css"),
    "js": ("text", "text/javascript"),
    "mjs": ("text", "text/javascript"),
    "ts": ("text", "text/typescript"),
    "tsx": ("text", "text/typescript"),
    "jsx": ("text", "text/javascript"),
    "json": ("text", "application/json"),
    "yaml": ("text", "application/yaml"),
    "yml": ("text", "application/yaml"),
    "xml": ("text", "application/xml"),
    "py": ("text", "text/x-python"),
    "qml": ("text", "text/plain"),
    "sh": ("text", "text/x-shellscript"),
    "csv": ("text", "text/csv"),
    "toml": ("text", "application/toml"),
    "ini": ("text", "text/plain"),
    "log": ("text", "text/plain"),
    "zip": ("archive", "application/zip"),
    "tar": ("archive", "application/x-tar"),
    "gz": ("archive", "application/gzip"),
    "tgz": ("archive", "application/gzip"),
    "mp3": ("audio", "audio/mpeg"),
    "flac": ("audio", "audio/flac"),
    "ogg": ("audio", "audio/ogg"),
    "wav": ("audio", "audio/wav"),
    "m4a": ("audio", "audio/mp4"),
    "opus": ("audio", "audio/opus"),
    "mp4": ("video", "video/mp4"),
    "mkv": ("video", "video/x-matroska"),
    "webm": ("video", "video/webm"),
    "mov": ("video", "video/quicktime"),
}

TEXT_EXT = {
    "txt", "md", "markdown", "html", "htm", "css", "js", "mjs", "ts", "tsx", "jsx",
    "json", "yaml", "yml", "xml", "py", "qml", "sh", "bash", "zsh", "csv", "toml",
    "ini", "conf", "cfg", "log", "rs", "go", "c", "h", "cpp", "hpp", "java", "lua",
    "rb", "php", "sql", "env",
}


def _read_head(path: Path, n: int = 512) -> bytes:
    with path.open("rb") as fh:
        return fh.read(n)


def _zip_kind(path: Path) -> tuple[str, str, str]:
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
    except zipfile.BadZipFile:
        return "archive", "application/zip", "zip"
    if "word/document.xml" in names:
        return "document", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    if "content.xml" in names and ("mimetype" in names or "META-INF/manifest.xml" in names):
        mime = "application/vnd.oasis.opendocument.text"
        try:
            with zipfile.ZipFile(path) as zf:
                if "mimetype" in names:
                    mime = zf.read("mimetype").decode("ascii", "replace").strip() or mime
        except Exception:
            pass
        if "opendocument.spreadsheet" in mime:
            return "document", mime, "ods"
        if "opendocument.presentation" in mime:
            return "document", mime, "odp"
        return "document", "application/vnd.oasis.opendocument.text", "odt"
    return "archive", "application/zip", "zip"


def _looks_text(data: bytes) -> bool:
    if not data:
        return True
    if b"\x00" in data:
        return False
    sample = data[:512]
    # UTF-8 válido ou Latin-1 imprimível
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError:
        pass
    printable = sum(1 for b in sample if b in (9, 10, 13) or 32 <= b < 127 or b >= 160)
    return printable / max(1, len(sample)) > 0.85


def detect(path: str | Path) -> dict:
    target = resolve_existing(path)
    if target.is_dir():
        return {
            "path": str(target),
            "name": target.name,
            "kind": "directory",
            "mime": "inode/directory",
            "ext": "",
            "format": "directory",
            "size": 0,
            "signature": "directory",
        }

    head = _read_head(target)
    ext = target.suffix.lower().lstrip(".")
    mime = ""
    fmt = ext
    kind = "unknown"
    signature = "unknown"

    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        mime, fmt, kind, signature = "image/png", "png", "image", "png"
    elif head.startswith(b"\xff\xd8\xff"):
        mime, fmt, kind, signature = "image/jpeg", "jpg", "image", "jpeg"
    elif head.startswith(b"GIF87a") or head.startswith(b"GIF89a"):
        mime, fmt, kind, signature = "image/gif", "gif", "image", "gif"
    elif head.startswith(b"RIFF") and b"WEBP" in head[:16]:
        mime, fmt, kind, signature = "image/webp", "webp", "image", "webp"
    elif len(head) >= 12 and head[4:8] == b"ftyp" and (b"avif" in head[8:32] or b"avis" in head[8:32]):
        mime, fmt, kind, signature = "image/avif", "avif", "image", "avif"
    elif head.startswith(b"%PDF"):
        mime, fmt, kind, signature = "application/pdf", "pdf", "document", "pdf"
    elif head.startswith(b"PK\x03\x04"):
        kind, mime, fmt = _zip_kind(target)
        signature = "zip"
    elif head.startswith(b"\x1f\x8b"):
        mime, fmt, kind, signature = "application/gzip", "gz", "archive", "gzip"
        # tar.gz
        if target.name.lower().endswith((".tar.gz", ".tgz")):
            fmt = "tar.gz"
    elif b"ustar" in head[:512]:
        mime, fmt, kind, signature = "application/x-tar", "tar", "archive", "tar"
    elif head.lstrip().startswith(b"{\\rtf"):
        mime, fmt, kind, signature = "application/rtf", "rtf", "document", "rtf"
    elif head.startswith(b"BM"):
        mime, fmt, kind, signature = "image/bmp", "bmp", "image", "bmp"
    elif head.lstrip().startswith(b"<svg") or (head.lstrip().startswith(b"<?xml") and b"<svg" in head[:400]):
        mime, fmt, kind, signature = "image/svg+xml", "svg", "image", "svg"
    elif head.lstrip().lower().startswith(b"<!doctype html") or head.lstrip().lower().startswith(b"<html"):
        mime, fmt, kind, signature = "text/html", "html", "text", "html"
    elif _looks_text(head):
        mapped = _EXT_KIND.get(ext)
        if mapped:
            kind, mime = mapped
            fmt = ext or "txt"
        else:
            kind, mime, fmt = "text", "text/plain", ext or "txt"
        signature = "text"
    else:
        mapped = _EXT_KIND.get(ext)
        if mapped:
            kind, mime = mapped
            fmt = ext
        signature = "binary"

    # MIME do sistema como complemento, nunca como única fonte
    file_mime = ""
    if which("file"):
        proc = run(["file", "-b", "--mime-type", str(target)], timeout=8)
        if proc.returncode == 0:
            file_mime = (proc.stdout or "").strip()

    if not mime and file_mime:
        mime = file_mime
        if mime.startswith("image/"):
            kind = "image"
        elif mime.startswith("audio/"):
            kind = "audio"
        elif mime.startswith("video/"):
            kind = "video"
        elif mime.startswith("text/"):
            kind = "text"

    try:
        size = target.stat().st_size
    except OSError as exc:
        raise UtilError(str(exc), "stat") from exc

    return {
        "path": str(target),
        "name": target.name,
        "kind": kind,
        "mime": mime or file_mime or "application/octet-stream",
        "file_mime": file_mime,
        "ext": ext,
        "format": fmt,
        "size": size,
        "signature": signature,
        "text_like": kind == "text" or ext in TEXT_EXT,
    }


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False
