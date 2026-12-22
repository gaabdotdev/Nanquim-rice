#!/usr/bin/env bash
# Load YAML config into CFG_* environment variables via python3.
# Requires python3 (stdlib only — minimal YAML subset parser for our schema).

_gaab_parse_config_py() {
  python3 - "$@" <<'PY'
import sys, re, json

path = sys.argv[1]
text = open(path, encoding="utf-8").read()

# Minimal indentation-based YAML subset → nested dict (enough for our schema).
# Supports: maps, lists of scalars, scalars (str/int/bool/null), comments.

def parse(src: str):
    lines = []
    for raw in src.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        lines.append((indent, raw.strip()))

    def parse_value(s: str):
        if s in ("true", "True"): return True
        if s in ("false", "False"): return False
        if s in ("null", "~", ""): return None
        if re.fullmatch(r"-?\d+", s): return int(s)
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            return s[1:-1]
        return s

    root = {}
    stack = [(-1, root)]  # (indent, container)

    i = 0
    while i < len(lines):
        indent, content = lines[i]
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]

        if content.startswith("- "):
            item = content[2:].strip()
            if not isinstance(parent, list):
                raise SystemExit(f"list item under non-list at: {content}")
            # inline map after dash not supported in v1
            parent.append(parse_value(item) if item else None)
            i += 1
            continue

        if ":" not in content:
            raise SystemExit(f"invalid line: {content}")
        key, _, rest = content.partition(":")
        key = key.strip()
        rest = rest.strip()

        if rest == "":
            # peek next
            if i + 1 < len(lines) and lines[i+1][0] > indent:
                nxt = lines[i+1][1]
                child = [] if nxt.startswith("- ") else {}
                if isinstance(parent, dict):
                    parent[key] = child
                stack.append((indent, child))
            else:
                if isinstance(parent, dict):
                    parent[key] = None
            i += 1
            continue

        if isinstance(parent, dict):
            parent[key] = parse_value(rest)
        i += 1

    return root

def flatten(d, prefix=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            p = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                out.update(flatten(v, p))
            elif isinstance(v, list):
                out[p] = json.dumps(v)
                out[p + ".__list"] = "1"
            else:
                if v is True: out[p] = "true"
                elif v is False: out[p] = "false"
                elif v is None: out[p] = ""
                else: out[p] = str(v)
    return out

data = parse(text)
flat = flatten(data)
for k, v in sorted(flat.items()):
    env = "CFG_" + k.upper().replace(".", "_").replace("-", "_")
    # shell-safe single-quoted
    esc = v.replace("'", "'\"'\"'")
    print(f"export {env}='{esc}'")
PY
}

load_config() {
  local file="$1"
  if [[ ! -f "$file" ]]; then
    log_error "config not found: $file"
    return 1
  fi
  if ! command_exists python3; then
    log_error "python3 required to parse config YAML"
    return 1
  fi
  local evals
  evals="$(_gaab_parse_config_py "$file")" || return 1
  eval "$evals"
  export GAAB_CONFIG_FILE="$file"
  log_info "loaded config: $file (profile=$(cfg profile unknown))"
}

# Apply profile overlays: modules list encoded as space-separated in CFG_PROFILE_MODULES
apply_profile() {
  local profile
  profile="$(cfg profile homelab)"
  case "$profile" in
    minimal)
      export CFG_DESKTOP_ENABLED=false
      export CFG_AI_OLLAMA=false
      export CFG_DEVELOPMENT_NODE=false
      ;;
    desktop)
      export CFG_DESKTOP_ENABLED=true
      export CFG_AI_OLLAMA=false
      ;;
    homelab)
      export CFG_DESKTOP_ENABLED=true
      export CFG_AI_OLLAMA=true
      ;;
    full)
      export CFG_DESKTOP_ENABLED=true
      export CFG_AI_OLLAMA=true
      export CFG_DEVELOPMENT_PYTHON=true
      export CFG_DEVELOPMENT_NODE=true
      export CFG_DEVELOPMENT_DOCKER=true
      ;;
    *)
      log_warning "unknown profile '$profile' — using values from YAML as-is"
      ;;
  esac
}
