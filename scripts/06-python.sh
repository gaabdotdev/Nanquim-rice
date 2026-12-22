#!/usr/bin/env bash
# 06 — Python (venv-ready, no break-system-packages)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"

apt_install python3 python3-pip python3-venv python3-dev build-essential

# Sanity: create and destroy a throwaway venv as target user
home="${GAAB_TARGET_HOME:?}"
tmp="$home/.cache/gaab-homelab/venv-smoke"
ensure_dir "$(dirname "$tmp")" 755 "${GAAB_TARGET_USER}:${GAAB_TARGET_USER}"
run_as_user python3 -m venv "$tmp"
run_as_user "$tmp/bin/python" -c 'import sys; assert sys.prefix != sys.base_prefix'
rm -rf "$tmp"
log_success "python3 venv smoke test OK"

# Document policy: no global pip installs
ensure_dir /opt/gaab/docs 755
cat >/opt/gaab/docs/python.md <<'EOF'
# Python on gaab-homelab

Use per-project virtualenvs:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Do **not** use `pip install --break-system-packages` as the default workflow.
EOF

ver="$(python3 --version 2>&1)"
report_set python "READY"
log_success "$ver"
