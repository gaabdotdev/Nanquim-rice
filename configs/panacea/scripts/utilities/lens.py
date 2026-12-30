"""Ferramentas sobre uma captura já existente. Processamento local."""

from __future__ import annotations

import colorsys
import re
import shutil
import subprocess
from pathlib import Path

from .detect import detect
from .runtime import UtilError, resolve_existing, run, unique_path, which


def _image(path: str) -> Path:
    target = resolve_existing(path)
    if not target.is_file():
        raise UtilError("a lente precisa de um ficheiro de imagem", "args")
    return target


def _ocr_langs() -> list[str]:
    proc = run(["tesseract", "--list-langs"], timeout=10)
    return [
        ln.strip()
        for ln in (proc.stdout or "").splitlines()
        if ln.strip() and not ln.strip().startswith("List")
    ]

def _default_ocr_lang(available: list[str]) -> str:
    # Português primeiro quando instalado; eng continua como fallback seguro.
    if "por" in available and "eng" in available:
        return "por+eng"
    if "por" in available:
        return "por"
    if "eng" in available:
        return "eng"
    usable = [code for code in available if code != "osd"]
    return usable[0] if usable else "eng"

def ocr(path: str, lang: str = "") -> dict:
    image = _image(path)
    if not which("tesseract"):
        raise UtilError("tesseract não está instalado", "missing-tool")
    available = _ocr_langs()
    chosen = lang.strip()
    detected = ""
    if not chosen:
        chosen = _default_ocr_lang(available)
        detected = chosen
    else:
        requested = [part.strip() for part in chosen.split("+") if part.strip()]
        missing = [part for part in requested if part not in available]
        if not requested or missing:
            raise UtilError(
                f"idioma OCR indisponível: {chosen}. Disponíveis: {', '.join(available)}",
                "missing-lang",
            )
        chosen = "+".join(requested)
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


def _clipboard_available() -> bool:
    return bool(which("wl-copy"))


def tools() -> dict:
    ocreg = bool(which("tesseract"))
    langs: list[str] = []
    if ocreg:
        proc = run(["tesseract", "--list-langs"], timeout=10)
        langs = [
            ln.strip()
            for ln in (proc.stdout or "").splitlines()
            if ln.strip() and not ln.strip().startswith("List")
        ]
    return {
        "ok": True,
        "tools": {
            "tesseract": ocreg,
            "zbarimg": bool(which("zbarimg")),
            "wl-copy": _clipboard_available(),
            "magick": bool(which("magick") or which("convert")),
            "xdg-open": bool(which("xdg-open")),
        },
        "ocr_langs": langs,
    }


def copy_text(text: str) -> dict:
    if not text or not text.strip():
        raise UtilError("não há texto para copiar", "args")
    if not which("wl-copy"):
        raise UtilError("wl-copy não está instalado (pacote wl-clipboard)", "missing-tool")
    try:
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
        code = proc.wait(timeout=10)
    except (FileNotFoundError, OSError) as exc:
        raise UtilError(f"wl-copy falhou: {exc}", "clipboard") from exc
    except subprocess.TimeoutExpired as exc:
        raise UtilError("wl-copy excedeu o tempo limite", "timeout") from exc
    if code != 0:
        raise UtilError("wl-copy falhou ao copiar o texto", "clipboard")
    return {"ok": True, "chars": len(text)}


def copy_image(path: str) -> dict:
    image = _image(path)
    if not which("wl-copy"):
        raise UtilError("wl-copy não está instalado (pacote wl-clipboard)", "missing-tool")
    mime = detect(image).get("mime") or "image/png"
    try:
        with image.open("rb") as handle:
            proc = subprocess.Popen(
                ["wl-copy", "-t", mime],
                stdin=handle,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            code = proc.wait(timeout=10)
    except FileNotFoundError as exc:
        raise UtilError("wl-copy não está instalado (pacote wl-clipboard)", "missing-tool") from exc
    except subprocess.TimeoutExpired as exc:
        raise UtilError("wl-copy excedeu o tempo limite", "timeout") from exc
    if code != 0:
        raise UtilError("wl-copy falhou ao copiar a imagem", "clipboard")
    return {"ok": True, "path": str(image), "mime": mime, "bytes": image.stat().st_size}


def save_copy(path: str) -> dict:
    image = _image(path)
    name = f"{image.stem}-copia{image.suffix}"
    dest = image.with_name(name)
    if dest.exists():
        dest = unique_path(image.parent, name)
    try:
        shutil.copy2(image, dest)
    except OSError as exc:
        raise UtilError(f"não foi possível salvar a cópia: {exc}", "save") from exc
    return {"ok": True, "path": str(dest), "source": str(image)}


def open_target(target: str) -> dict:
    raw = str(target or "").strip()
    if not raw:
        raise UtilError("nada para abrir", "args")
    is_url = raw.startswith(("http://", "https://"))
    if is_url:
        if not re.match(r"^https?://[^\s]+$", raw):
            raise UtilError("link inválido", "args")
    else:
        raw = str(resolve_existing(raw))
    if not which("xdg-open"):
        raise UtilError("xdg-open não está instalado (pacote xdg-utils)", "missing-tool")
    try:
        proc = subprocess.Popen(
            ["xdg-open", raw],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
    except FileNotFoundError as exc:
        raise UtilError("xdg-open não está instalado (pacote xdg-utils)", "missing-tool") from exc
    try:
        _, stderr = proc.communicate(timeout=1.5)
    except subprocess.TimeoutExpired:
        # Continua a abrir em segundo plano; não bloquear o popup.
        return {"ok": True, "target": raw, "launched": True}
    if proc.returncode != 0:
        raise UtilError((stderr or "xdg-open falhou").strip(), "open")
    return {"ok": True, "target": raw, "launched": True}


def inspect(path: str) -> dict:
    image = _image(path)
    caps = tools()["tools"]
    codes: list[dict] = []
    code_error = ""
    if caps["zbarimg"]:
        try:
            codes = scan_codes(str(image))["codes"]
        except UtilError as exc:
            code_error = exc.message
    else:
        code_error = "zbarimg não está instalado (pacote zbar-tools)"
    text = ""
    ocr_error = ""
    lang = ""
    if caps["tesseract"]:
        try:
            result = ocr(str(image))
            text = result.get("text") or ""
            lang = result.get("lang") or ""
        except UtilError as exc:
            ocr_error = exc.message
    else:
        ocr_error = "tesseract não está instalado (pacote tesseract-ocr)"
    urls: list[str] = []
    sources = [c.get("data", "") for c in codes] + [text]
    for source in sources:
        for match in re.findall(r"https?://[^\s<>\"']+", source or ""):
            clean = match.rstrip(").,;]}")
            if clean and clean not in urls:
                urls.append(clean)
    return {
        "ok": True,
        "path": str(image),
        "codes": codes,
        "count": len(codes),
        "text": text,
        "lang": lang,
        "urls": urls,
        "tools": caps,
        "ocr_error": ocr_error,
        "code_error": code_error,
    }
