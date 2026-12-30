#!/usr/bin/env bash
# Encaminha para o CLI Python das utilidades do Panacea.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$ROOT/utilities/cli.py" "$@"
