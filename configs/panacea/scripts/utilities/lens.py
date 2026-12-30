"""Ferramentas sobre uma captura já existente. Processamento local."""

from __future__ import annotations

import colorsys
import re
from pathlib import Path

from .runtime import UtilError, resolve_existing, run, which


def _image(path: str) -> Path:
    target = resolve_existing(path)
    if not target.is_file():
        raise UtilError("a lente precisa de um ficheiro de imagem", "args")
    return target


def ocr(path: str, lang: str = "") -> dict:
    image = _image(path)
    if not which("tesseract"):
        raise UtilError("tesseract não está instalado", "missing-tool")
    langs_proc = run(["tesseract", "--list-langs"], timeout=10)
    available = [ln.strip() for ln in (langs_proc.stdout or "").splitlines() if ln.strip() and not ln.startswith("List")]
    chosen = lang.strip()
    detected = ""
    if not chosen:
        # OSD não identifica idioma de escrita latina com segurança; preferir eng
        chosen = "eng" if "eng" in available else (available[0] if available else "eng")
        detected = chosen
    elif chosen not in available:
        raise UtilError(f"idioma OCR indisponível: {chosen}. Disponíveis: {', '.join(available)}", "missing-lang")
    proc = run(["tesseract", str(image), "stdout", "-l", chosen], timeout=60)
    if proc.returncode != 0:
        raise UtilError((proc.stderr or "OCR falhou").strip(), "ocr")
    text = proc.stdout or ""
    return {
        "ok": True,
        "text": text,
        "lang": chosen,
        "detected": detected or chosen,
        "available_langs": available,
    }


def scan_codes(path: str) -> dict:
    image = _image(path)
    if not which("zbarimg"):
        raise UtilError("zbarimg não está instalado", "missing-tool")
    proc = run(["zbarimg", "--xml", "-q", str(image)], timeout=20)
    raw = proc.stdout or ""
    codes = []
    if raw.strip():
        clean = re.sub(r'\sxmlns="[^"]+"', "", raw)
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(clean)
            for elem in root.iter():
                if not elem.tag.endswith("symbol"):
                    continue
                kind = elem.get("type") or "CODE"
                data = ""
                for child in elem:
                    if child.tag.endswith("data"):
                        data = child.text or ""
                codes.append({"type": kind, "data": data})
        except Exception as exc:
            raise UtilError(f"falha a ler códigos: {exc}", "scan") from exc
    return {"ok": True, "codes": codes, "count": len(codes)}


def _rgb_at(path: Path, x: int, y: int) -> tuple[int, int, int]:
    magick = which("magick") or which("convert")
    if not magick:
        raise UtilError("ImageMagick não está instalado", "missing-tool")
    proc = run([magick, str(path), "-format", f"%[pixel:p{{{x},{y}}}]", "info:"], timeout=15)
    if proc.returncode != 0:
        raise UtilError((proc.stderr or "não foi possível ler o pixel").strip(), "color")
    text = (proc.stdout or "").strip()
    # srgba(1,2,3,1) ou #RRGGBB
    m = re.search(r"(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", text)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    m = re.search(r"#([0-9a-fA-F]{6})", text)
    if m:
        h = m.group(1)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    raise UtilError(f"cor ilegível: {text}", "color")


def color_at(path: str, x: int, y: int) -> dict:
    image = _image(path)
    r, g, b = _rgb_at(image, int(x), int(y))
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return {
        "ok": True,
        "x": int(x),
        "y": int(y),
        "hex": f"#{r:02X}{g:02X}{b:02X}",
        "rgb": [r, g, b],
        "hsl": [round(h * 360, 1), round(s * 100, 1), round(l * 100, 1)],
    }


def mask_rect(path: str, x: int, y: int, w: int, h: int, dest: str | None = None) -> dict:
    image = _image(path)
    magick = which("magick") or which("convert")
    if not magick:
        raise UtilError("ImageMagick não está instalado", "missing-tool")
    out = Path(dest) if dest else image.with_name(image.stem + "-masked.png")
    if out.exists() and dest is None:
        n = 2
        while True:
            candidate = image.with_name(f"{image.stem}-masked-{n}.png")
            if not candidate.exists():
                out = candidate
                break
            n += 1
    # pixelizar a região
    proc = run(
        [
            magick, str(image),
            "(", "-clone", "0", "-crop", f"{int(w)}x{int(h)}+{int(x)}+{int(y)}",
            "-scale", "8%", "-scale", "1250%", ")",
            "-geometry", f"+{int(x)}+{int(y)}", "-composite",
            str(out),
        ],
        timeout=30,
    )
    if proc.returncode != 0 or not out.exists():
        raise UtilError((proc.stderr or "falha ao mascarar").strip(), "mask")
    return {"ok": True, "path": str(out)}


def export_image(path: str, dest_fmt: str, dest: str | None = None) -> dict:
    from .convert import convert_one
    options = {"notify": False}
    if dest:
        options["out_dir"] = str(Path(dest).parent)
    result = convert_one(path, dest_fmt, options)
    return result
