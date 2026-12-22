#!/usr/bin/env python3
"""Valida uma configuração do Kitty com o analisador da versão instalada.

O Kitty ignora includes ausentes e opções desconhecidas, emitindo mensagens
em stderr. Este script trata essas mensagens como falha.
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path


ERROR_MARKERS = (
    "Could not find included config file",
    "Ignoring unknown config key",
    "Ignoring invalid config line",
    "Errors parsing configuration",
    "Invalid",
    "Error",
    "error",
)


def main() -> int:
    if len(sys.argv) != 2:
        print("Uso: validate-kitty.py CAMINHO/kitty.conf", file=sys.stderr)
        return 2

    config = Path(sys.argv[1]).expanduser()
    if not config.is_file():
        print(f"FALHA: arquivo não encontrado: {config}", file=sys.stderr)
        return 1

    try:
        from kitty.config import load_config
    except Exception as exc:  # pragma: no cover - depende da instalação
        print(f"FALHA: não foi possível carregar o analisador do Kitty: {exc}", file=sys.stderr)
        return 1

    bad_lines: list[object] = []
    stderr = io.StringIO()
    stdout = io.StringIO()
    try:
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            options = load_config(str(config), accumulate_bad_lines=bad_lines)
    except Exception as exc:
        print(f"FALHA: erro ao analisar {config}: {exc}", file=sys.stderr)
        return 1

    messages = [line for line in (stderr.getvalue() + "\n" + stdout.getvalue()).splitlines() if line.strip()]
    problems = [line for line in messages if any(marker in line for marker in ERROR_MARKERS)]
    for item in bad_lines:
        problems.append(str(item))

    if problems:
        print(f"FALHA: configuração do Kitty inválida: {config}", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1

    print(f"OK: configuração do Kitty válida: {config}")
    print(
        "  font_family={font} font_size={size} shell={shell} "
        "shell_integration={integration} scrollback_lines={scrollback} "
        "background_opacity={opacity}".format(
            font=options.font_family,
            size=options.font_size,
            shell=options.shell,
            integration=",".join(sorted(options.shell_integration)),
            scrollback=options.scrollback_lines,
            opacity=options.background_opacity,
        )
    )
    print(f"  foreground={options.foreground} background={options.background}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
