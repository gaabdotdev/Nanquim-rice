#!/usr/bin/env python3
"""Lista jobs e, opcionalmente, inicia um job registrado e aguarda o resultado.

Uso:
    python3 shared/sdk/examples/python/jobs.py
    python3 shared/sdk/examples/python/jobs.py --submit diagnostics.doctor
    RICE_MOCK=1 python3 shared/sdk/examples/python/jobs.py --submit network.benchmark
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))

from rice_sdk import RiceClient, RiceError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submit", help="tipo de job registrado")
    args = parser.parse_args()
    try:
        with RiceClient(mock=os.environ.get("RICE_MOCK") == "1") as client:
            output: dict = {"jobs": client.jobs(limit=10)}
            if args.submit:
                job = client.submit_job(args.submit)
                finished = client.wait_job(job["id"])
                output["submitted"] = {key: finished.get(key) for key in ("id", "type", "state", "progress", "result", "error")}
                output["logs"] = client.job_logs(job["id"])
    except RiceError as exc:
        print(json.dumps({"error": exc.code, "message": exc.message}, ensure_ascii=False))
        return 1
    print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
