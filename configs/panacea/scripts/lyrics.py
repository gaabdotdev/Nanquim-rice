#!/usr/bin/env python3
"""Consulta a letra sincronizada pelo provider LRCLIB do RICE.

Uso: lyrics.py TITULO ARTISTA ALBUM DURACAO_SEGUNDOS
Saída: uma linha JSON com state e lines.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import yaml

def find_rice_root() -> Path:
    candidates = []
    env_dir = os.environ.get("RICE_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    home = Path.home()
    candidates.extend([
        home / ".local" / "share" / "gaab-homelab" / "rice",
        home / "src" / "Panacea",
        home / "Documentos" / "gitHub" / "RICE",
    ])
    for root in candidates:
        if (root / "modules" / "media" / "python" / "lyrics.py").is_file():
            return root / "modules" / "media"
    return candidates[0] / "modules" / "media"


RICE = find_rice_root()
LYRICS_MODULE = RICE / "python" / "lyrics.py"
DEFAULT_CONFIG = RICE / "config" / "media.yaml"
LOCAL_CONFIG = Path.home() / ".config" / "rice" / "media.local.yaml"
RICE_CORE = RICE.parent.parent / "core"


def load_lyrics():
    spec = importlib.util.spec_from_file_location("rice_lyrics", LYRICS_MODULE)
    if spec is None or spec.loader is None:
        raise RuntimeError("módulo de letras do RICE indisponível")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(RICE_CORE))
    spec.loader.exec_module(module)
    return module


def settings() -> dict:
    data = yaml.safe_load(DEFAULT_CONFIG.read_text(encoding="utf-8")) or {}
    if LOCAL_CONFIG.is_file():
        override = yaml.safe_load(LOCAL_CONFIG.read_text(encoding="utf-8")) or {}
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(data.get(key), dict):
                data[key].update(value)
            else:
                data[key] = value
    return data.get("lyrics") or {}


def emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def main() -> int:
    args = sys.argv[1:]
    if len(args) < 2:
        emit({"state": "not_found", "lines": [], "reason": "título ou artista indisponível"})
        return 0

    title = args[0].strip()
    artist = args[1].strip()
    album = args[2].strip() if len(args) > 2 and args[2].strip() else None
    duration = None
    if len(args) > 3:
        try:
            value = int(round(float(args[3])))
            duration = value if value > 0 else None
        except ValueError:
            duration = None

    if not title or not artist:
        emit({"state": "not_found", "lines": [], "reason": "título ou artista indisponível"})
        return 0

    cfg = settings()
    if not cfg.get("enabled", True):
        emit({"state": "unavailable", "lines": [], "reason": "consulta de letras desativada"})
        return 0

    try:
        lyrics = load_lyrics()
        data = lyrics.lookup(title, artist, album, duration, cfg)
    except Exception as exc:
        emit({"state": "error", "lines": [], "reason": type(exc).__name__})
        return 0

    if data.get("error"):
        emit({"state": "unavailable", "lines": [], "reason": str(data.get("error"))})
        return 0
    if not data.get("found") or data.get("instrumental"):
        emit({"state": "not_found", "lines": [], "reason": data.get("reason") or "nenhuma letra encontrada"})
        return 0

    lines = lyrics.parse_lrc(data.get("synced"))
    lines = [line for line in lines if isinstance(line, dict)]
    if not lines or not any(str(line.get("text", "")).strip() for line in lines):
        emit({"state": "static" if data.get("plain") else "not_found", "lines": []})
        return 0

    emit({
        "state": "synchronized",
        "lines": [{"time_ms": int(line.get("time_ms", 0)), "text": str(line.get("text", ""))} for line in lines],
        "id": data.get("id"),
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
