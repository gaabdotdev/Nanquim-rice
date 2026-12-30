"""Conversor local de imagens e documentos, com motores substituíveis."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .detect import detect
from .preview import _docx_text, _odt_text, _pdf_text, _rtf_text, _sanitize_svg
from .runtime import (
    UtilError,
    append_history,
    ensure_parent_writable,
    notify,
    partial_path,
    publish,
    resolve_existing,
    run,
    temp_dir,
    unique_path,
    which,
)

IMAGE_OUT = ("png", "jpg", "webp", "avif")
IMAGE_IN = ("png", "jpg", "jpeg", "webp", "avif", "svg", "gif")

# Rotas anunciadas só quando o motor local consegue produzi-las.
DOC_ROUTES = {
    "pdf": ("md", "txt", "docx"),
    "docx": ("pdf", "md", "odt", "html", "txt"),
    "odt": ("pdf", "docx", "md", "txt"),
    "md": ("pdf", "docx", "html", "txt"),
    "markdown": ("pdf", "docx", "html", "txt"),
    "html": ("pdf", "md", "txt"),
    "htm": ("pdf", "md", "txt"),
    "rtf": ("pdf", "docx", "txt", "md"),
    "txt": ("pdf", "html", "md"),
}


def engines() -> dict:
    return {
        "magick": bool(which("magick") or which("convert")),
        "soffice": bool(which("soffice") or which("libreoffice")),
        "pdftotext": bool(which("pdftotext")),
        "pdftohtml": bool(which("pdftohtml")),
        "pdftoppm": bool(which("pdftoppm")),
        "tesseract": bool(which("tesseract")),
        "markdown_it": _has_markdown_it(),
    }


def _has_markdown_it() -> bool:
    try:
        import markdown_it  # noqa: F401
        return True
    except Exception:
        return False


def _magick() -> str:
    path = which("magick") or which("convert")
    if not path:
        raise UtilError("ImageMagick não está instalado", "missing-tool")
    return path


def _soffice() -> str:
    path = which("soffice") or which("libreoffice")
    if not path:
        raise UtilError("LibreOffice não está instalado", "missing-tool")
    return path


def image_targets(fmt: str) -> list[str]:
    fmt = "jpg" if fmt == "jpeg" else fmt
    if fmt not in IMAGE_IN and fmt != "jpeg":
        return []
    if not engines()["magick"]:
        return []
    outs = []
    for dest in IMAGE_OUT:
        if dest == fmt or (fmt == "jpg" and dest == "jpg"):
            continue
        if fmt == "svg" and dest == "avif":
            # SVG→AVIF passa por raster PNG; o motor consegue, mas a rota
            # anunciada fica nas três pedidas. AVIF continua disponível se o
            # magick escrever AVIF.
            pass
        outs.append(dest)
    # confirmar escrita real dos formatos menos óbvios
    return [d for d in outs if _can_write_image(d)]


def _can_write_image(fmt: str) -> bool:
    if fmt in {"png", "jpg"}:
        return True
    # probe rápido em cache
    marker = Path("/tmp")  # not used
    del marker
    try:
        magick = _magick()
    except UtilError:
        return False
    proc = run([magick, "-list", "format"], timeout=10)
    blob = (proc.stdout or "").upper()
    key = {"jpg": "JPEG", "webp": "WEBP", "avif": "AVIF", "png": "PNG"}.get(fmt, fmt.upper())
    for line in blob.splitlines():
        if key in line and "W" in line.split()[2] if len(line.split()) > 2 else False:
            return True
        # formato típico: "WEBP  WEBP      rw+"
        parts = line.split()
        if parts and parts[0].rstrip("*") == key and len(parts) >= 3 and "w" in parts[2].lower():
            return True
    return fmt in {"png", "jpg", "webp"}  # webp já confirmado neste ambiente


def doc_targets(fmt: str) -> list[str]:
    routes = list(DOC_ROUTES.get(fmt, ()))
    eng = engines()
    out = []
    for dest in routes:
        if dest in {"pdf", "docx", "odt", "html"} and dest != "html":
            if dest == "pdf" and not eng["soffice"] and fmt not in {"md", "markdown", "html", "htm", "txt"}:
                continue
            if dest in {"docx", "odt"} and fmt == "pdf":
                # LibreOffice deste ambiente não exporta PDF→DOCX. A rota usa
                # reconstrução aproximada a partir do texto estruturado.
                out.append(dest)
                continue
            if dest in {"pdf", "docx", "odt"} and not eng["soffice"] and fmt not in {"md", "markdown"}:
                continue
        if dest == "md" and fmt == "pdf" and not (eng["pdftohtml"] or eng["pdftotext"]):
            continue
        if dest == "pdf" and fmt in {"md", "markdown", "txt"} and not eng["soffice"]:
            continue
        out.append(dest)
    # unique preserve order
    seen = set()
    ordered = []
    for item in out:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def capabilities(path: str) -> dict:
    info = detect(path)
    fmt = info["format"]
    if fmt == "jpeg":
        fmt = "jpg"
    targets = []
    if info["kind"] == "image":
        targets = image_targets(fmt if fmt != "jpg" else "jpg")
        if fmt == "jpg":
            targets = image_targets("jpg")
    elif fmt in DOC_ROUTES or info["format"] in DOC_ROUTES:
        targets = doc_targets(info["format"])
    return {
        "ok": True,
        "path": info["path"],
        "format": info["format"],
        "kind": info["kind"],
        "targets": targets,
        "engines": engines(),
        "approximate": info["format"] == "pdf",
    }


def capabilities_many(paths: list[str]) -> dict:
    if not paths:
        raise UtilError("nenhum ficheiro indicado", "args")
    items = [capabilities(path) for path in paths]
    shared = list(items[0]["targets"])
    for item in items[1:]:
        shared = [dest for dest in shared if dest in item["targets"]]
    formats = sorted({item["format"] for item in items})
    return {
        "ok": True,
        "path": items[0]["path"],
        "format": items[0]["format"] if len(formats) == 1 else "mixed",
        "formats": formats,
        "kind": items[0]["kind"],
        "targets": shared,
        "engines": engines(),
        "approximate": any(item.get("approximate") for item in items),
        "count": len(items),
    }


def _dest_path(src: Path, dest_fmt: str, out_dir: Path | None, overwrite: bool) -> Path:
    directory = out_dir if out_dir else src.parent
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{src.stem}.{dest_fmt if dest_fmt != 'jpg' else 'jpg'}"
    candidate = directory / name
    if candidate.exists():
        if overwrite:
            if candidate.resolve() == src.resolve():
                raise UtilError("a conversão não substitui o original", "conflict")
            return candidate
        return unique_path(directory, name)
    return candidate


def _validate_output(path: Path, dest_fmt: str) -> None:
    if not path.exists() or path.stat().st_size == 0:
        raise UtilError("a conversão não gerou um ficheiro válido", "empty-output")
    info = detect(path)
    expected = {
        "jpg": "jpg",
        "jpeg": "jpg",
        "png": "png",
        "webp": "webp",
        "avif": "avif",
        "pdf": "pdf",
        "docx": "docx",
        "odt": "odt",
        "html": "html",
        "md": "md",
        "txt": "txt",
    }.get(dest_fmt, dest_fmt)
    if dest_fmt in {"md", "txt", "html"}:
        if info["size"] <= 0:
            raise UtilError("saída de texto vazia", "empty-output")
        return
    if expected == "jpg" and info["format"] not in {"jpg", "jpeg"}:
        raise UtilError(f"assinatura inesperada: {info['format']}", "bad-output")
    elif expected not in {"jpg"} and info["format"] != expected and not (
        dest_fmt == "html" and info["kind"] == "text"
    ):
        # html pode ser detectado como texto
        if not (dest_fmt == "html" and info["format"] in {"html", "htm", "txt"}):
            if info["format"] != expected:
                raise UtilError(f"assinatura inesperada: {info['format']}", "bad-output")


def convert_image(src: Path, dest: Path, dest_fmt: str, options: dict) -> dict:
    magick = _magick()
    info = detect(src)
    warnings = []
    args = [magick, str(src)]

    # orientação
    args += ["-auto-orient"]

    width = options.get("width")
    height = options.get("height")
    keep_ratio = options.get("keep_ratio", True)
    if width or height:
        if keep_ratio:
            geom = f"{int(width) if width else ''}x{int(height) if height else ''}"
            args += ["-resize", geom]
        else:
            if not width or not height:
                raise UtilError("redimensionar sem proporção exige largura e altura", "args")
            args += ["-resize", f"{int(width)}x{int(height)}!"]

    quality = options.get("quality")
    if quality is not None and dest_fmt in {"jpg", "webp", "avif"}:
        args += ["-quality", str(int(quality))]

    strip = options.get("strip_metadata", False)
    if strip:
        args += ["-strip"]

    background = options.get("background") or "#ffffff"
    wants_alpha = dest_fmt in {"png", "webp", "avif", "gif"}
    src_alpha = info["format"] in {"png", "webp", "avif", "gif", "svg"}

    if dest_fmt == "jpg":
        if src_alpha:
            warnings.append("JPEG não preserva transparência; o fundo foi aplicado")
        args += ["-background", background, "-alpha", "remove", "-alpha", "off"]
    elif not options.get("keep_transparency", True) and src_alpha:
        warnings.append("transparência removida a pedido")
        args += ["-background", background, "-alpha", "remove", "-alpha", "off"]
    elif wants_alpha:
        args += ["-alpha", "on"]

    if info["format"] == "gif":
        # comportamento explícito: primeiro fotograma, salvo pedido de todos
        if options.get("gif_frames") == "all" and dest_fmt in {"webp", "gif"}:
            warnings.append("GIF animado convertido com todos os fotogramas quando o destino permite")
        else:
            args = [magick, f"{src}[0]"] + args[2:]
            warnings.append("GIF animado: foi usado o primeiro fotograma")

    safe_svg = None
    if info["format"] == "svg":
        warnings.append("SVG rasterizado localmente; scripts e recursos remotos não são executados")
        safe_svg = dest.with_name(dest.stem + ".panacea-safe.svg")
        raw = src.read_text(encoding="utf-8", errors="replace")
        safe_svg.write_text(_sanitize_svg(raw), encoding="utf-8")
        args = [magick, "-background", "none", str(safe_svg)] + args[2:]

    if dest_fmt in {"jpg", "webp"} and info["format"] in {"jpg", "webp", "avif"}:
        warnings.append("conversão entre formatos com perda não recupera qualidade")

    args.append(str(dest))
    try:
        proc = run(args, timeout=120)
        if proc.returncode != 0:
            raise UtilError((proc.stderr or "falha no ImageMagick").strip(), "convert")
        _validate_output(dest, dest_fmt)
    finally:
        if safe_svg and safe_svg.exists():
            safe_svg.unlink()
    return {"warnings": warnings}


def _html_escape(text: str) -> str:
    return html.escape(text, quote=True)


def markdown_to_html(text: str) -> str:
    if _has_markdown_it():
        from markdown_it import MarkdownIt
        body = MarkdownIt("commonmark", {"html": False}).render(text)
    else:
        body = "<pre>" + _html_escape(text) + "</pre>"
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Panacea</title></head>"
        f"<body>{body}</body></html>"
    )


def _pdf_markdown(path: Path) -> tuple[str, list[str]]:
    warnings = []
    if which("pdftohtml"):
        proc = run(["pdftohtml", "-xml", "-stdout", "-i", str(path)], timeout=60)
        if proc.returncode == 0 and (proc.stdout or "").strip():
            md, warn = _pdfxml_to_markdown(proc.stdout)
            warnings.extend(warn)
            if md.strip():
                return md, warnings
    text = _pdf_text(path)
    if text.strip():
        warnings.append("estrutura aproximada a partir do texto extraído")
        return _plain_to_markdown(text), warnings
    return "", warnings


def _pdfxml_to_markdown(xml_text: str) -> tuple[str, list[str]]:
    warnings = ["PDF convertido com estrutura aproximada (títulos, parágrafos e páginas)"]
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return "", ["XML do PDF inválido"]
    fonts = {}
    for spec in root.findall("fontspec"):
        fonts[spec.get("id")] = int(float(spec.get("size") or 0))
    sizes = sorted({s for s in fonts.values() if s}, reverse=True)
    pages = []
    for page in root.findall("page"):
        lines = []
        texts = list(page.findall("text"))
        # agrupar por posição vertical aproximada
        rows: dict[int, list] = {}
        for node in texts:
            top = int(float(node.get("top") or 0))
            key = top // 3
            rows.setdefault(key, []).append(node)
        for key in sorted(rows):
            nodes = sorted(rows[key], key=lambda n: int(float(n.get("left") or 0)))
            pieces = ["".join(n.itertext()).strip() for n in nodes]
            pieces = [p for p in pieces if p]
            if len(pieces) >= 3:
                content = " | ".join(pieces)
            else:
                content = " ".join(pieces).strip()
            if not content:
                continue
            size = fonts.get(nodes[0].get("font"), 0)
            bold = nodes[0].find("b") is not None
            prefix = ""
            if sizes and size >= sizes[0] and (bold or size > (sizes[1] if len(sizes) > 1 else 0)):
                prefix = "# "
            elif len(sizes) > 1 and size >= sizes[1] and bold:
                prefix = "## "
            elif content.startswith(("•", "-", "*")):
                prefix = "- "
                content = content.lstrip("•-* ").strip()
            # links
            href = None
            for n in nodes:
                a = n.find("a")
                if a is not None and a.get("href"):
                    href = a.get("href")
            if href and href.startswith(("http://", "https://", "mailto:")):
                content = f"[{content}]({href})"
            lines.append(prefix + content)
        pages.append("\n\n".join(lines))
    md = "\n\n----\n\n".join(p for p in pages if p.strip())
    return md, warnings


def _plain_to_markdown(text: str) -> str:
    lines = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            lines.append("")
            continue
        stripped = line.strip()
        if stripped.isupper() and 3 < len(stripped) < 80:
            lines.append("# " + stripped.title())
        elif re.match(r"^(\d+[\).\]]|[-*•])\s+", stripped):
            lines.append(re.sub(r"^(\d+[\).\]]|[-*•])\s+", "- ", stripped))
        else:
            lines.append(stripped)
    return "\n".join(lines).strip() + "\n"


def _needs_ocr(text: str) -> bool:
    return len(re.sub(r"\s+", "", text or "")) < 40


def ocr_pdf(path: Path, lang: str = "eng") -> tuple[str, list[str]]:
    warnings = []
    if not which("pdftoppm") or not which("tesseract"):
        raise UtilError("OCR local indisponível: faltam pdftoppm ou tesseract", "missing-tool")
    langs = run(["tesseract", "--list-langs"], timeout=10)
    available = set((langs.stdout or "").split())
    if lang not in available:
        warnings.append(f"idioma OCR '{lang}' indisponível; a usar eng")
        lang = "eng" if "eng" in available else next(iter(available - {"osd"}), "eng")
    with temp_dir("ocr-") as tmp:
        proc = run(["pdftoppm", "-png", "-r", "200", str(path), str(Path(tmp) / "page")], timeout=120)
        if proc.returncode != 0:
            raise UtilError("não foi possível rasterizar o PDF para OCR", "ocr")
        pages = sorted(Path(tmp).glob("page*.png"))
        chunks = []
        for page in pages:
            out = run(["tesseract", str(page), "stdout", "-l", lang], timeout=60)
            if out.returncode == 0:
                chunks.append(out.stdout or "")
        text = "\n\n".join(chunks).strip()
        if not text:
            raise UtilError("OCR não extraiu texto", "ocr")
        warnings.append(f"OCR local ({lang})")
        return text, warnings


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _write_minimal_docx(path: Path, paragraphs: list[str]) -> None:
    body = []
    for para in paragraphs:
        body.append(
            "<w:p><w:r><w:t xml:space=\"preserve\">"
            + _html_escape(para)
            + "</w:t></w:r></w:p>"
        )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>" + "".join(body) + "</w:body></w:document>"
    )
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document)


def _soffice_convert(src: Path, dest: Path, dest_fmt: str) -> None:
    soffice = _soffice()
    filt = {
        "pdf": "pdf",
        "docx": "docx",
        "odt": "odt",
        "html": "html",
        "txt": "txt:Text",
    }.get(dest_fmt)
    if not filt:
        raise UtilError(f"LibreOffice não cobre o destino {dest_fmt}", "args")
    with temp_dir("lo-") as tmp:
        proc = run(
            [soffice, "--headless", "--norestore", "--convert-to", filt, "--outdir", tmp, str(src)],
            timeout=120,
        )
        produced = list(Path(tmp).glob(f"*.{dest_fmt}"))
        if not produced:
            # txt filter may still write .txt
            produced = [p for p in Path(tmp).iterdir() if p.is_file() and p.suffix.lower() == f".{dest_fmt}"]
        if proc.returncode != 0 or not produced:
            err = (proc.stderr or proc.stdout or "LibreOffice falhou").strip()
            raise UtilError(err, "convert")
        shutil.copy2(produced[0], dest)


def _extract_doc_text(src: Path, fmt: str) -> str:
    if fmt == "pdf":
        return _pdf_text(src)
    if fmt == "docx":
        return _docx_text(src)
    if fmt == "odt":
        return _odt_text(src)
    if fmt == "rtf":
        return _rtf_text(src)
    if fmt in {"html", "htm"}:
        raw = src.read_text(encoding="utf-8", errors="replace")
        raw = re.sub(r"(?is)<script\b.*?>.*?</script>", "", raw)
        raw = re.sub(r"(?is)<style\b.*?>.*?</style>", "", raw)
        raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
        raw = re.sub(r"(?i)</p>", "\n\n", raw)
        raw = re.sub(r"(?i)</h([1-6])>", "\n\n", raw)
        text = re.sub(r"<[^>]+>", "", raw)
        return html.unescape(text)
    return src.read_text(encoding="utf-8", errors="replace")


def convert_document(src: Path, dest: Path, dest_fmt: str, options: dict) -> dict:
    info = detect(src)
    fmt = info["format"]
    warnings = []
    ocr_used = False

    if fmt == "pdf":
        text = _pdf_text(src)
        if options.get("ocr") or _needs_ocr(text):
            if _needs_ocr(text):
                warnings.append("PDF sem texto extraível suficiente")
            if options.get("ocr"):
                text, ocr_warn = ocr_pdf(src, options.get("ocr_lang") or "eng")
                warnings.extend(ocr_warn)
                ocr_used = True
            elif _needs_ocr(text):
                warnings.append("ative OCR para documentos digitalizados")
        if dest_fmt == "txt":
            _write_text(dest, text)
        elif dest_fmt == "md":
            if ocr_used:
                md = _plain_to_markdown(text)
                warnings.append("Markdown de OCR preserva parágrafos; a hierarquia visual pode perder-se")
            else:
                md, md_warn = _pdf_markdown(src)
                warnings.extend(md_warn)
                if not md.strip():
                    md = _plain_to_markdown(text)
            _write_text(dest, md)
        elif dest_fmt == "docx":
            warnings.append("PDF para DOCX é aproximado: texto e parágrafos, sem o layout original")
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()] or [text]
            _write_minimal_docx(dest, paragraphs)
        else:
            raise UtilError(f"destino não suportado para PDF: {dest_fmt}", "args")
        _validate_output(dest, dest_fmt)
        return {"warnings": warnings, "ocr": ocr_used, "approximate": True}

    if fmt in {"md", "markdown"}:
        source = src.read_text(encoding="utf-8", errors="replace")
        if dest_fmt == "html":
            _write_text(dest, markdown_to_html(source))
        elif dest_fmt == "txt":
            _write_text(dest, source)
        elif dest_fmt in {"pdf", "docx"}:
            with temp_dir("md-") as tmp:
                html_path = Path(tmp) / "doc.html"
                html_path.write_text(markdown_to_html(source), encoding="utf-8")
                if dest_fmt == "docx":
                    # Writer/Web exporta HTML para ODT, não directamente para DOCX.
                    odt_path = Path(tmp) / "doc.odt"
                    _soffice_convert(html_path, odt_path, "odt")
                    _soffice_convert(odt_path, dest, "docx")
                    warnings.append("Markdown para DOCX passa por HTML e ODT; o layout é aproximado")
                else:
                    _soffice_convert(html_path, dest, dest_fmt)
                    warnings.append("Markdown para PDF passa por HTML; o layout é aproximado")
        else:
            raise UtilError(f"destino não suportado para Markdown: {dest_fmt}", "args")
        _validate_output(dest, dest_fmt)
        return {"warnings": warnings, "ocr": False, "approximate": dest_fmt in {"pdf", "docx"}}

    if fmt in {"html", "htm"}:
        if dest_fmt == "md":
            text = _extract_doc_text(src, fmt)
            _write_text(dest, _plain_to_markdown(text))
            warnings.append("HTML para Markdown é aproximado")
        elif dest_fmt == "txt":
            _write_text(dest, _extract_doc_text(src, fmt))
        elif dest_fmt == "pdf":
            _soffice_convert(src, dest, "pdf")
        else:
            raise UtilError(f"destino não suportado para HTML: {dest_fmt}", "args")
        _validate_output(dest, dest_fmt)
        return {"warnings": warnings, "ocr": False, "approximate": dest_fmt == "md"}

    # DOCX, ODT, RTF, TXT via LibreOffice quando o destino é Office/PDF
    if dest_fmt in {"pdf", "docx", "odt", "html", "txt"} and fmt in {"docx", "odt", "rtf", "txt"}:
        if dest_fmt == "txt" and fmt in {"docx", "odt", "rtf"}:
            _soffice_convert(src, dest, "txt")
        elif dest_fmt == fmt:
            raise UtilError("origem e destino são iguais", "args")
        else:
            try:
                _soffice_convert(src, dest, dest_fmt)
            except UtilError:
                if dest_fmt == "html":
                    text = _extract_doc_text(src, fmt)
                    _write_text(dest, markdown_to_html(text))
                    warnings.append("HTML gerado a partir do texto extraído")
                else:
                    raise
        if dest_fmt == "md":
            pass
        _validate_output(dest, dest_fmt)
        return {"warnings": warnings, "ocr": False, "approximate": False}

    if dest_fmt == "md" and fmt in {"docx", "odt", "rtf", "txt"}:
        # HTML intermédio preserva melhor títulos e listas quando o LibreOffice exporta
        text = ""
        if engines()["soffice"] and fmt != "txt":
            try:
                with temp_dir("mdsrc-") as tmp:
                    html_dest = Path(tmp) / "out.html"
                    _soffice_convert(src, html_dest, "html")
                    text = _extract_doc_text(html_dest, "html")
            except UtilError:
                text = ""
        if not text:
            text = _extract_doc_text(src, fmt)
            warnings.append("Markdown gerado a partir do texto extraído")
        else:
            warnings.append("Markdown aproximado a partir de HTML intermédio")
        _write_text(dest, _plain_to_markdown(text))
        _validate_output(dest, "md")
        return {"warnings": warnings, "ocr": False, "approximate": True}

    raise UtilError(f"conversão não suportada: {fmt} → {dest_fmt}", "unsupported")


def convert_one(path: str, dest_fmt: str, options: dict | None = None) -> dict:
    options = options or {}
    src = resolve_existing(path)
    info = detect(src)
    dest_fmt = dest_fmt.lower().lstrip(".")
    if dest_fmt == "jpeg":
        dest_fmt = "jpg"
    out_dir = Path(options["out_dir"]).expanduser().resolve() if options.get("out_dir") else None
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
    overwrite = bool(options.get("overwrite"))
    dest = _dest_path(src, dest_fmt, out_dir, overwrite)
    ensure_parent_writable(dest)

    caps = capabilities(str(src))
    if dest_fmt not in caps["targets"]:
        raise UtilError(
            f"conversão não disponível: {info['format']} → {dest_fmt}",
            "unsupported",
        )

    partial = partial_path(dest)
    if partial.exists():
        partial.unlink()
    published = False
    try:
        if info["kind"] == "image":
            detail = convert_image(src, partial, dest_fmt, options)
        else:
            detail = convert_document(src, partial, dest_fmt, options)
        _validate_output(partial, dest_fmt)
        publish(partial, dest)
        published = True
    finally:
        if not published and partial.exists():
            partial.unlink()

    result = {
        "ok": True,
        "source": str(src),
        "path": str(dest),
        "format": dest_fmt,
        "warnings": detail.get("warnings") or [],
        "ocr": detail.get("ocr", False),
        "approximate": detail.get("approximate", False),
        "kept_original": True,
    }
    append_history("convert", {"source": str(src), "path": str(dest), "format": dest_fmt})
    if options.get("notify", True):
        notify("Conversão concluída", dest.name, str(dest))
    return result


def convert_batch(paths: list[str], dest_fmt: str, options: dict | None = None) -> dict:
    options = dict(options or {})
    options["notify"] = False
    results = []
    errors = []
    total = len(paths)
    for i, path in enumerate(paths, start=1):
        print(f"PROGRESS {int((i - 1) * 100 / max(1, total))}", flush=True)
        try:
            results.append(convert_one(path, dest_fmt, options))
        except UtilError as exc:
            errors.append({"path": path, "error": exc.message, "code": exc.code})
        except Exception as exc:
            errors.append({"path": path, "error": str(exc), "code": "error"})
    print("PROGRESS 100", flush=True)
    if results and options.get("notify_batch", True):
        notify("Conversão em lote", f"{len(results)} concluída(s), {len(errors)} falha(s)")
    # cancelamento chega como SIGTERM e não deve anunciar sucesso
    return {
        "ok": not errors,
        "results": results,
        "errors": errors,
        "converted": len(results),
        "failed": len(errors),
    }
