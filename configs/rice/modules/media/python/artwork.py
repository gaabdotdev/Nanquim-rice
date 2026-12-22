"""Cache local das capas informadas pelos players MPRIS."""

from __future__ import annotations

import hashlib
import os
import urllib.parse
import urllib.request
from pathlib import Path

from rice_core import paths

SIGNATURES = {
    b"\xff\xd8\xff": "jpg",
    b"\x89PNG\r\n\x1a\n": "png",
    b"GIF87a": "gif",
    b"GIF89a": "gif",
}


def cache_dir() -> Path:
    return paths.ensure_private_dir(paths.rice_cache() / "media" / "artwork")


def image_type(data: bytes) -> str | None:
    for signature, kind in SIGNATURES.items():
        if data.startswith(signature):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def image_info(path: Path) -> dict:
    info = {"path": str(path), "bytes": path.stat().st_size, "format": None, "width": None, "height": None}
    data = path.read_bytes()[:32]
    info["format"] = image_type(data)
    try:
        from PIL import Image

        with Image.open(path) as image:
            info["width"], info["height"] = image.size
            info["format"] = (image.format or "").lower() or info["format"]
            image.verify()
            info["valid"] = True
    except ImportError:
        info["valid"] = info["format"] is not None
    except Exception:
        info["valid"] = False
    return info


def fetch(url: str | None, *, max_bytes: int, timeout: float) -> dict:
    if not url:
        return {"available": False, "local_path": None, "reason": "o player não informou capa"}
    parsed = urllib.parse.urlparse(url)
    key = hashlib.sha256(url.encode()).hexdigest()
    directory = cache_dir()

    for existing in directory.glob(f"{key}.*"):
        if existing.suffix == ".tmp":
            continue
        info = image_info(existing)
        if info.get("valid"):
            os.utime(existing, None)
            return {"available": True, "local_path": str(existing), "source": url, "cached": True, **{k: info[k] for k in ("format", "width", "height", "bytes")}}
        existing.unlink(missing_ok=True)

    if parsed.scheme == "file":
        source = Path(urllib.request.url2pathname(parsed.path))
        if not source.is_file():
            return {"available": False, "local_path": None, "source": url, "reason": "arquivo de capa não encontrado"}
        if source.stat().st_size > max_bytes:
            return {"available": False, "local_path": None, "source": url, "reason": "capa maior que o limite configurado"}
        data = source.read_bytes()
    elif parsed.scheme == "https":
        request = urllib.request.Request(url, headers={"User-Agent": "RICE-Media/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                length = response.headers.get("Content-Length")
                if length and int(length) > max_bytes:
                    return {"available": False, "local_path": None, "source": url, "reason": "capa maior que o limite configurado"}
                data = response.read(max_bytes + 1)
        except Exception as exc:
            return {"available": False, "local_path": None, "source": url, "reason": f"falha ao baixar a capa: {exc}"}
        if len(data) > max_bytes:
            return {"available": False, "local_path": None, "source": url, "reason": "capa maior que o limite configurado"}
    else:
        return {"available": False, "local_path": None, "source": url, "reason": f"esquema de URL não aceito: {parsed.scheme or 'vazio'}"}

    kind = image_type(data)
    if not kind:
        return {"available": False, "local_path": None, "source": url, "reason": "o conteúdo recebido não é uma imagem reconhecida"}
    target = directory / f"{key}.{kind}"
    temporary = directory / f"{key}.tmp"
    temporary.write_bytes(data)
    temporary.chmod(0o600)
    temporary.replace(target)
    info = image_info(target)
    if not info.get("valid"):
        target.unlink(missing_ok=True)
        return {"available": False, "local_path": None, "source": url, "reason": "a imagem não passou na verificação de integridade"}
    return {"available": True, "local_path": str(target), "source": url, "cached": False,
            **{k: info[k] for k in ("format", "width", "height", "bytes")}}


def usage() -> dict:
    directory = cache_dir()
    files = [item for item in directory.iterdir() if item.is_file()]
    return {"directory": str(directory), "files": len(files), "bytes": sum(item.stat().st_size for item in files)}


def clear() -> dict:
    directory = cache_dir()
    removed = 0
    for item in directory.iterdir():
        if item.is_file() and not item.is_symlink():
            item.unlink()
            removed += 1
    return {"removed": removed, "directory": str(directory)}


def enforce_limit(limit: int) -> int:
    directory = cache_dir()
    files = sorted((item for item in directory.iterdir() if item.is_file()), key=lambda item: item.stat().st_atime)
    total = sum(item.stat().st_size for item in files)
    removed = 0
    for item in files:
        if total <= limit:
            break
        size = item.stat().st_size
        item.unlink()
        total -= size
        removed += 1
    return removed
