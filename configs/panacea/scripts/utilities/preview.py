"""Pré-visualização segura. Não executa conteúdo."""

from __future__ import annotations

import html
import json
import os
import re
import tarfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .detect import TEXT_EXT, detect
from .runtime import UtilError, cache_dir, human_size, run, which

MAX_TEXT = 256 * 1024
MAX_ARCHIVE_LIST = 400
MAX_IMAGE_BYTES = 80 * 1024 * 1024
MAX_RENDER_EDGE = 2400


def _safe_text(data: bytes) -> str:
    text = data.decode("utf-8", "replace")
    return text.replace("\x00", "")


def _dimensions(path: Path) -> str:
    if not which("magick") and not which("identify"):
        return ""
    cmd = ["magick", "identify", "-format", "%w×%h", str(path)] if which("magick") else ["identify", "-format", "%w×%h", str(path)]
    proc = run(cmd, timeout=12)
    if proc.returncode == 0:
        return (proc.stdout or "").strip()
    return ""


def _media_meta(path: Path) -> dict:
    if not which("ffprobe"):
        return {}
    proc = run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration,format_name:stream=codec_type,codec_name,width,height",
            "-of", "json", str(path),
        ],
        timeout=15,
    )
    if proc.returncode != 0:
        return {}
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {}
    meta = {}
    fmt = data.get("format") or {}
    if fmt.get("duration"):
        try:
            meta["duration"] = round(float(fmt["duration"]), 2)
        except ValueError:
            pass
    if fmt.get("format_name"):
        meta["container"] = fmt["format_name"]
    for stream in data.get("streams") or []:
        if stream.get("codec_type") == "video" and stream.get("width"):
            meta["resolution"] = f"{stream.get('width')}×{stream.get('height')}"
            meta["vcodec"] = stream.get("codec_name")
        if stream.get("codec_type") == "audio" and "acodec" not in meta:
            meta["acodec"] = stream.get("codec_name")
    return meta


def _docx_text(path: Path, limit: int = MAX_TEXT) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except (KeyError, zipfile.BadZipFile, OSError) as exc:
        raise UtilError(f"DOCX inválido: {exc}", "malformed") from exc
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise UtilError(f"DOCX malformado: {exc}", "malformed") from exc
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines = []
    for para in root.findall(".//w:p", ns):
        bits = [node.text or "" for node in para.findall(".//w:t", ns)]
        lines.append("".join(bits))
        if sum(len(x) + 1 for x in lines) > limit:
            lines.append("…")
            break
    return "\n".join(lines)


def _odt_text(path: Path, limit: int = MAX_TEXT) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("content.xml")
    except (KeyError, zipfile.BadZipFile, OSError) as exc:
        raise UtilError(f"ODT inválido: {exc}", "malformed") from exc
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise UtilError(f"ODT malformado: {exc}", "malformed") from exc
    lines = []
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in {"p", "h"}:
            text = "".join(node.itertext()).strip()
            lines.append(text)
            if sum(len(x) + 1 for x in lines) > limit:
                lines.append("…")
                break
    return "\n".join(lines)


def _rtf_text(path: Path, limit: int = MAX_TEXT) -> str:
    raw = path.read_bytes()[: limit * 2]
    text = raw.decode("latin-1", "replace")
    text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
    text = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", text)
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _pdf_text(path: Path, limit: int = MAX_TEXT) -> str:
    if not which("pdftotext"):
        return ""
    proc = run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"], timeout=30)
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "")[:limit]


def _pdf_pages(path: Path) -> int:
    if not which("pdfinfo"):
        return 1
    proc = run(["pdfinfo", str(path)], timeout=12)
    if proc.returncode != 0:
        return 1
    for line in (proc.stdout or "").splitlines():
        if line.lower().startswith("pages:"):
            try:
                return max(1, int(line.split(":", 1)[1].strip()))
            except ValueError:
                return 1
    return 1


def _render_pdf_page(path: Path, page: int = 1) -> str:
    if not which("pdftoppm"):
        return ""
    page = max(1, int(page))
    out_base = cache_dir() / f"pdf-{abs(hash(str(path)))}-{int(path.stat().st_mtime)}-p{page}"
    png = Path(str(out_base) + ".png")
    if not png.exists():
        proc = run(
            ["pdftoppm", "-png", "-f", str(page), "-l", str(page), "-singlefile", "-scale-to", str(MAX_RENDER_EDGE), str(path), str(out_base)],
            timeout=30,
        )
        if proc.returncode != 0 or not png.exists():
            return ""
    return str(png)


def raster_svg(path: Path, dest: Path) -> bool:
    """Rasteriza um SVG já sanitizado. Não usa o ficheiro original."""
    if not which("magick"):
        return False
    raw = path.read_text(encoding="utf-8", errors="replace")
    safe = cache_dir() / f"svg-safe-{abs(hash(str(path)))}-{int(path.stat().st_mtime)}.svg"
    safe.write_text(_sanitize_svg(raw), encoding="utf-8")
    proc = run(["magick", "-background", "none", str(safe), str(dest)], timeout=20)
    return proc.returncode == 0 and dest.exists() and dest.stat().st_size > 0


def _sanitize_svg(raw: str) -> str:
    cleaned = re.sub(r"(?is)<script\b.*?>.*?</script>", "", raw)
    cleaned = re.sub(r"(?is)<foreignObject\b.*?>.*?</foreignObject>", "", cleaned)
    cleaned = re.sub(r"(?i)\son[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", cleaned)
    cleaned = re.sub(r"(?i)(href|xlink:href)\s*=\s*(\"|')\s*(https?:|//|javascript:)", r"\1=\2blocked:", cleaned)
    cleaned = re.sub(r"(?is)<image\b[^>]*>", "", cleaned)
    cleaned = re.sub(r"(?i)url\(\s*['\"]?\s*(https?:|//|javascript:)", "url(blocked:", cleaned)
    return cleaned


def _archive_list(path: Path, info: dict) -> list[str]:
    names: list[str] = []
    fmt = info.get("format")
    try:
        if fmt == "zip" or info.get("signature") == "zip":
            with zipfile.ZipFile(path) as zf:
                for item in zf.infolist()[:MAX_ARCHIVE_LIST]:
                    names.append(f"{item.filename}\t{item.file_size}")
        elif fmt in {"tar", "tar.gz", "gz"} or info.get("signature") in {"tar", "gzip"}:
            mode = "r:gz" if info.get("signature") == "gzip" or str(path).endswith((".gz", ".tgz")) else "r:"
            if fmt == "gz" and not str(path).lower().endswith((".tar.gz", ".tgz")):
                names.append(path.name + " (gzip, conteúdo único)")
            else:
                with tarfile.open(path, mode) as tf:
                    for i, member in enumerate(tf):
                        if i >= MAX_ARCHIVE_LIST:
                            names.append("…")
                            break
                        names.append(f"{member.name}\t{member.size}")
        else:
            names.append("formato de arquivo não listável com segurança")
    except (tarfile.TarError, zipfile.BadZipFile, OSError) as exc:
        raise UtilError(f"arquivo compactado inválido: {exc}", "malformed") from exc
    return names


def preview(path: str | Path, page: int = 1) -> dict:
    info = detect(path)
    target = Path(info["path"])
    result = {
        "ok": True,
        "path": info["path"],
        "name": info["name"],
        "kind": info["kind"],
        "mime": info["mime"],
        "format": info["format"],
        "size": info["size"],
        "size_human": human_size(info["size"]),
        "view": "none",
        "text": "",
        "image": "",
        "meta": {},
        "warning": "",
        "error": "",
    }

    try:
        if info["kind"] == "directory":
            result["view"] = "none"
            result["warning"] = "diretório"
            return result

        if info["kind"] == "image":
            if info["size"] > MAX_IMAGE_BYTES:
                result["view"] = "too_large"
                result["error"] = "imagem demasiado grande para pré-visualização integral"
                return result
            if info["format"] == "svg":
                raw = target.read_text(encoding="utf-8", errors="replace")[:MAX_TEXT]
                result["view"] = "svg"
                result["text"] = _sanitize_svg(raw)
                # raster local, sem rede
                if which("magick"):
                    out = cache_dir() / f"svg-{abs(hash(str(target)))}-{int(target.stat().st_mtime)}.png"
                    if raster_svg(target, out):
                        result["image"] = str(out)
                result["meta"]["note"] = "SVG mostrado sem scripts nem recursos remotos"
            else:
                result["view"] = "image"
                result["image"] = str(target)
                dims = _dimensions(target)
                if dims:
                    result["meta"]["resolution"] = dims
                if info["format"] == "gif":
                    result["meta"]["animated"] = "gif"
            return result

        if info["format"] == "pdf":
            pages = _pdf_pages(target)
            page = max(1, min(int(page or 1), pages))
            text = _pdf_text(target)
            rendered = _render_pdf_page(target, page)
            result["view"] = "pdf"
            result["text"] = text
            result["image"] = rendered
            result["meta"]["pages"] = pages
            result["meta"]["page"] = page
            result["meta"]["pages_preview"] = page
            if not text.strip():
                result["warning"] = "PDF sem texto extraível; pode ser digitalizado"
            return result

        if info["format"] == "docx":
            result["view"] = "text"
            result["text"] = _docx_text(target)
            return result
        if info["format"] == "odt":
            result["view"] = "text"
            result["text"] = _odt_text(target)
            return result
        if info["format"] == "rtf":
            result["view"] = "text"
            result["text"] = _rtf_text(target)
            return result

        if info["kind"] == "archive":
            listing = _archive_list(target, info)
            result["view"] = "archive"
            result["text"] = "\n".join(listing)
            result["meta"]["entries"] = len(listing)
            return result

        if info["kind"] in {"audio", "video"}:
            result["view"] = info["kind"]
            result["meta"].update(_media_meta(target))
            if info["kind"] == "video":
                result["image"] = str(target)
            return result

        if info["kind"] == "text" or info.get("text_like") or info["ext"] in TEXT_EXT:
            if info["size"] > MAX_TEXT:
                data = target.read_bytes()[:MAX_TEXT]
                result["warning"] = "mostrados apenas os primeiros 256 KB"
            else:
                data = target.read_bytes()
            text = _safe_text(data)
            if info["format"] in {"html", "htm"}:
                result["view"] = "text"
                result["text"] = text
                result["meta"]["note"] = "HTML mostrado como código; scripts não são executados"
            elif info["format"] == "json":
                try:
                    parsed = json.loads(text)
                    text = json.dumps(parsed, ensure_ascii=False, indent=2)
                except json.JSONDecodeError:
                    result["warning"] = "JSON inválido; mostrado o texto bruto"
                result["view"] = "text"
                result["text"] = text
            else:
                result["view"] = "text"
                result["text"] = text
            result["meta"]["lines"] = text.count("\n") + (1 if text else 0)
            return result

        result["view"] = "none"
        result["warning"] = "formato sem pré-visualização direta"
        return result
    except UtilError:
        raise
    except Exception as exc:
        result["ok"] = False
        result["view"] = "none"
        result["error"] = f"falha ao pré-visualizar: {exc}"
        return result
