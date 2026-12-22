#!/usr/bin/env bash
# Deployment da experiência Deep Atlantic.
# A implementação está em deploy.py.
set -Eeuo pipefail
here="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$here/deploy.py" "$@"
