#!/usr/bin/env python3
"""CLI das utilidades do Panacea. Saída JSON, excepto progresso de lote."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# permite executar o ficheiro directamente
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from utilities import convert, fileops, lens, preview  # type: ignore
    from utilities.detect import detect  # type: ignore
    from utilities.runtime import UtilError, install_cancel_handler, read_history  # type: ignore
else:
    from . import convert, fileops, lens, preview
    from .detect import detect
    from .runtime import UtilError, install_cancel_handler, read_history


def emit(payload: dict, code: int = 0) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return code


def fail(exc: Exception) -> int:
    if isinstance(exc, UtilError):
        return emit({"ok": False, "error": exc.message, "code": exc.code}, 1)
    return emit({"ok": False, "error": str(exc), "code": "error"}, 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="panacea-utilities")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("detect")
    p.add_argument("path")

    p = sub.add_parser("preview")
    p.add_argument("path")
    p.add_argument("--page", type=int, default=1)

    p = sub.add_parser("capabilities")
    p.add_argument("paths", nargs="+")

    p = sub.add_parser("convert")
    p.add_argument("paths", nargs="+")
    p.add_argument("--to", required=True)
    p.add_argument("--out-dir")
    p.add_argument("--quality", type=int)
    p.add_argument("--width", type=int)
    p.add_argument("--height", type=int)
    p.add_argument("--keep-ratio", action="store_true", default=True)
    p.add_argument("--no-keep-ratio", action="store_true")
    p.add_argument("--background", default="#ffffff")
    p.add_argument("--strip-metadata", action="store_true")
    p.add_argument("--keep-transparency", action="store_true", default=True)
    p.add_argument("--no-transparency", action="store_true")
    p.add_argument("--ocr", action="store_true")
    p.add_argument("--ocr-lang", default="eng")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--gif-frames", choices=("first", "all"), default="first")

    p = sub.add_parser("history")
    p.add_argument("--limit", type=int, default=40)

    p = sub.add_parser("engines")

    p = sub.add_parser("copypath")
    p.add_argument("paths", nargs="+")
    p.add_argument("--relative", action="store_true")
    p.add_argument("--base")

    p = sub.add_parser("size")
    p.add_argument("paths", nargs="+")

    p = sub.add_parser("sha256")
    p.add_argument("path")

    p = sub.add_parser("perms")
    p.add_argument("path")

    p = sub.add_parser("chmod")
    p.add_argument("path")
    p.add_argument("mode")
    p.add_argument("extra", nargs="*")

    p = sub.add_parser("compress")
    p.add_argument("paths", nargs="+")
    p.add_argument("--format", default="zip", choices=("zip", "tar.gz"))
    p.add_argument("--dest")

    p = sub.add_parser("extract")
    p.add_argument("path")
    p.add_argument("--dest")

    p = sub.add_parser("rename-batch")
    p.add_argument("paths", nargs="+")
    p.add_argument("--pattern", required=True)
    p.add_argument("--start", type=int, default=1)

    p = sub.add_parser("trash")
    p.add_argument("paths", nargs="+")

    p = sub.add_parser("terminal")
    p.add_argument("path")

    p = sub.add_parser("reveal")
    p.add_argument("path")

    p = sub.add_parser("ocr")
    p.add_argument("path")
    p.add_argument("--lang", default="")

    p = sub.add_parser("codes")
    p.add_argument("path")

    p = sub.add_parser("color")
    p.add_argument("path")
    p.add_argument("x", type=int)
    p.add_argument("y", type=int)

    p = sub.add_parser("mask")
    p.add_argument("path")
    p.add_argument("x", type=int)
    p.add_argument("y", type=int)
    p.add_argument("w", type=int)
    p.add_argument("h", type=int)
    p.add_argument("--dest")

    p = sub.add_parser("export")
    p.add_argument("path")
    p.add_argument("--to", required=True)

    sub.add_parser("tools")

    p = sub.add_parser("inspect")
    p.add_argument("path")

    p = sub.add_parser("copy-image")
    p.add_argument("path")

    p = sub.add_parser("copy-text")
    p.add_argument("--text")

    p = sub.add_parser("save-copy")
    p.add_argument("path")

    p = sub.add_parser("open")
    p.add_argument("target")

    args = parser.parse_args(argv)
    install_cancel_handler()
    try:
        if args.cmd == "detect":
            data = detect(args.path)
            data["ok"] = True
            return emit(data)
        if args.cmd == "preview":
            return emit(preview.preview(args.path, page=args.page))
        if args.cmd == "capabilities":
            if len(args.paths) == 1:
                return emit(convert.capabilities(args.paths[0]))
            return emit(convert.capabilities_many(args.paths))
        if args.cmd == "engines":
            return emit({"ok": True, "engines": convert.engines()})
        if args.cmd == "history":
            return emit({"ok": True, "items": read_history(args.limit)})
        if args.cmd == "convert":
            options = {
                "out_dir": args.out_dir,
                "quality": args.quality,
                "width": args.width,
                "height": args.height,
                "keep_ratio": not args.no_keep_ratio,
                "background": args.background,
                "strip_metadata": args.strip_metadata,
                "keep_transparency": not args.no_transparency,
                "ocr": args.ocr,
                "ocr_lang": args.ocr_lang,
                "overwrite": args.overwrite,
                "gif_frames": args.gif_frames,
            }
            if len(args.paths) == 1:
                return emit(convert.convert_one(args.paths[0], args.to, options))
            result = convert.convert_batch(args.paths, args.to, options)
            return emit(result, 0 if result["ok"] else 1)
        if args.cmd == "copypath":
            return emit(fileops.copy_paths(args.paths, absolute=not args.relative, base=args.base))
        if args.cmd == "size":
            return emit(fileops.dir_size(args.paths))
        if args.cmd == "sha256":
            return emit(fileops.sha256_file(args.path))
        if args.cmd == "perms":
            return emit(fileops.permissions(args.path))
        if args.cmd == "chmod":
            paths = [args.path] + list(args.extra)
            last = None
            for item in paths:
                last = fileops.chmod_path(item, args.mode)
            last["count"] = len(paths)
            return emit(last)
        if args.cmd == "compress":
            return emit(fileops.compress(args.paths, args.dest, args.format))
        if args.cmd == "extract":
            return emit(fileops.extract(args.path, args.dest))
        if args.cmd == "rename-batch":
            return emit(fileops.batch_rename(args.paths, args.pattern, args.start))
        if args.cmd == "trash":
            return emit(fileops.trash(args.paths))
        if args.cmd == "terminal":
            return emit(fileops.open_terminal(args.path))
        if args.cmd == "reveal":
            return emit(fileops.reveal(args.path))
        if args.cmd == "ocr":
            return emit(lens.ocr(args.path, args.lang))
        if args.cmd == "codes":
            return emit(lens.scan_codes(args.path))
        if args.cmd == "color":
            return emit(lens.color_at(args.path, args.x, args.y))
        if args.cmd == "mask":
            return emit(lens.mask_rect(args.path, args.x, args.y, args.w, args.h, args.dest))
        if args.cmd == "export":
            return emit(lens.export_image(args.path, args.to))
        if args.cmd == "tools":
            return emit(lens.tools())
        if args.cmd == "inspect":
            return emit(lens.inspect(args.path))
        if args.cmd == "copy-image":
            return emit(lens.copy_image(args.path))
        if args.cmd == "copy-text":
            text = args.text if args.text is not None else sys.stdin.read()
            return emit(lens.copy_text(text))
        if args.cmd == "save-copy":
            return emit(lens.save_copy(args.path))
        if args.cmd == "open":
            return emit(lens.open_target(args.target))
        return emit({"ok": False, "error": "comando desconhecido"}, 1)
    except Exception as exc:
        return fail(exc)


if __name__ == "__main__":
    sys.exit(main())
