#!/usr/bin/env python3
"""Acompanha eventos da API local durante alguns segundos.

Uso:
    python3 shared/sdk/examples/python/events.py --duration 5
    RICE_MOCK=1 python3 shared/sdk/examples/python/events.py --duration 5 --emit media.track.changed
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))

from rice_sdk import RiceClient, RiceError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--name", help="prefixo de eventos")
    parser.add_argument("--emit", help="evento simulado emitido durante a assinatura; somente com RICE_MOCK=1")
    args = parser.parse_args()
    mock = os.environ.get("RICE_MOCK") == "1"
    if args.emit and not mock:
        print("--emit só é aceito no modo simulado.", file=sys.stderr)
        return 2
    try:
        with RiceClient(mock=mock) as client:
            client.subscribe([args.name] if args.name else [])
            if args.emit:
                def emit() -> None:
                    with RiceClient(mock=True) as emitter:
                        emitter.mock_emit(args.emit)

                threading.Timer(0.5, emit).start()
            for event in _events(client, args.duration):
                print(json.dumps(event, ensure_ascii=False), flush=True)
    except RiceError as exc:
        print(json.dumps({"error": exc.code, "message": exc.message}, ensure_ascii=False))
        return 3
    return 0


def _events(client: RiceClient, duration: float):
    for message in client.notifications(duration=duration):
        if message.get("method") == "events.event":
            yield message["params"]["event"]
        elif message.get("method") == "events.gap":
            yield {"gap": message.get("params")}


if __name__ == "__main__":
    raise SystemExit(main())
