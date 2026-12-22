#!/usr/bin/env python3
"""Gera um arquivo de sessão do Kitty a partir da saída JSON de `kitten @ ls`.

O Kitty 0.41.1 carrega sessões com `kitty --session`, mas a ação
`save_as_session` só existe a partir do Kitty 0.43.0. Este conversor
registra abas, títulos, diretórios, layout e o comando de cada janela.

A disposição exata dos splits não é registrada por `kitten @ ls`.
As janelas de uma aba são recriadas no layout informado pela aba.
"""

from __future__ import annotations

import json
import shlex
import sys


def quote(value: str) -> str:
    return shlex.quote(value)


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        print(f"session-from-ls: JSON inválido: {exc}", file=sys.stderr)
        return 1

    lines = [
        "# Sessão gerada por rice-terminal session save.",
        "# Origem: kitten @ ls.",
        "# A posição exata dos splits não faz parte dessa saída.",
        "",
    ]

    first_os_window = True
    for os_window in data:
        if not first_os_window:
            lines.append("new_os_window")
        first_os_window = False

        wm_class = os_window.get("wm_class")
        if wm_class:
            lines.append(f"os_window_class {wm_class}")

        first_tab = True
        for tab in os_window.get("tabs", []):
            title = tab.get("title") or ""
            if first_tab:
                if title:
                    lines.append(f"# Aba: {title}")
                first_tab = False
            else:
                lines.append("")
                lines.append(f"new_tab {title}".rstrip())

            layout = tab.get("layout")
            if layout:
                lines.append(f"layout {layout}")

            for window in tab.get("windows", []):
                cwd = window.get("cwd")
                if cwd:
                    lines.append(f"cd {cwd}")

                options = []
                window_title = window.get("title")
                if window_title:
                    options.append(f"--title {quote(window_title)}")

                command = []
                processes = window.get("foreground_processes") or []
                if processes:
                    command = list(processes[0].get("cmdline") or [])
                if not command:
                    command = list(window.get("cmdline") or [])

                # Shells interativos são reabertos como o shell padrão.
                if command and command[0].lstrip("-").rsplit("/", 1)[-1] in {
                    "bash",
                    "zsh",
                    "fish",
                    "sh",
                } and len(command) == 1:
                    command = []

                parts = ["launch", *options]
                if command:
                    parts.extend(quote(part) for part in command)
                lines.append(" ".join(parts))

            if tab.get("is_focused"):
                lines.append("focus")

    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
