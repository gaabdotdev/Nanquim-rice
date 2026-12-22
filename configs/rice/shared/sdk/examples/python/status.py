#!/usr/bin/env python3
"""Consulta status do sistema, da rede e da música pela API local.

Uso:
    python3 shared/sdk/examples/python/status.py
    RICE_MOCK=1 python3 shared/sdk/examples/python/status.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))

from rice_sdk import RiceClient, RiceError  # noqa: E402


def main() -> int:
    mock = os.environ.get("RICE_MOCK") == "1"
    try:
        with RiceClient(mock=mock) as client:
            info = client.hello()
            result = {
                "mode": info.get("mode"),
                "backend_version": info.get("backend_version"),
                "system": client.system_status().get("data"),
                "network": client.network_status().get("data"),
                "media": client.media_status().get("data"),
                "state_network": {
                    key: value
                    for key, value in client.state("network").items()
                    if key in {"category", "source", "timestamp", "available", "age_seconds", "stale", "mode"}
                },
            }
    except RiceError as exc:
        print(json.dumps({"error": exc.code, "message": exc.message}, ensure_ascii=False))
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
