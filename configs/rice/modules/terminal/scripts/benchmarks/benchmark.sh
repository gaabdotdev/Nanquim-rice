#!/usr/bin/env bash
# Mede o custo de inicialização do terminal e das ferramentas.
# Resultados: $XDG_STATE_HOME/rice/terminal/benchmarks/
#
# Uso:
#   rice-terminal benchmark
#   rice-terminal benchmark --shell
#   rice-terminal benchmark --plugins
#   rice-terminal benchmark --completion

set -Eeuo pipefail

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/rice/terminal/benchmarks"
MODE="all"
RUNS="${RICE_BENCH_RUNS:-10}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --shell) MODE="shell" ;;
        --plugins) MODE="plugins" ;;
        --completion) MODE="completion" ;;
        --all) MODE="all" ;;
        --runs) RUNS="${2:?--runs exige um número}"; shift ;;
        -h|--help)
            sed -n '2,9p' "$0"
            exit 0
            ;;
        *) printf 'benchmark: opção desconhecida: %s\n' "$1" >&2; exit 2 ;;
    esac
    shift
done

mkdir -p -- "$STATE_DIR"
chmod 700 -- "$STATE_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$STATE_DIR/benchmark-$MODE-$STAMP.json"
if command -v rice >/dev/null 2>&1; then
    REPO_ROOT="$(dirname -- "$(readlink -f -- "$(command -v rice)")")"
else
    REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../.." && pwd -P)"
fi

python3 - "$OUT" "$MODE" "$RUNS" "$REPO_ROOT" <<'PY'
import json, os, shutil, statistics, subprocess, sys, time
from pathlib import Path

out, mode, runs, repo = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
home = Path.home()

def available(cmd):
    return Path(cmd[0]).exists() or shutil.which(cmd[0]) is not None

def measure(name, cmd, group, env=None, warmup=2):
    item = {"name": name, "group": group, "command": cmd}
    if not available(cmd):
        item["status"] = "unavailable"
        return item
    environment = os.environ.copy()
    environment["TERM"] = "xterm-kitty"
    if env:
        environment.update(env)
    samples, codes = [], []
    for i in range(warmup + runs):
        start = time.perf_counter()
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=environment)
        elapsed = (time.perf_counter() - start) * 1000
        if i >= warmup:
            samples.append(elapsed)
        if proc.returncode != 0:
            codes.append(proc.returncode)
    ordered = sorted(samples)
    item.update({
        "status": "measured",
        "runs": len(samples),
        "mean_ms": round(statistics.mean(samples), 2),
        "median_ms": round(statistics.median(samples), 2),
        "min_ms": round(min(samples), 2),
        "max_ms": round(max(samples), 2),
        "p95_ms": round(ordered[max(0, int(len(ordered) * 0.95) - 1)], 2),
        "nonzero_exit_codes": sorted(set(codes)),
    })
    return item

starship_config = str(home / ".config/starship/starship.toml")
cases = []

if mode in ("all", "shell"):
    cases += [
        ("Fish interativo", ["fish", "-i", "-c", "exit"], "shell", None),
        ("Fish sem configuração do usuário", ["fish", "--no-config", "-i", "-c", "exit"], "shell", None),
        ("Bash interativo", ["bash", "-i", "-c", "exit"], "shell", None),
        ("Zsh interativo", ["zsh", "-i", "-c", "exit"], "shell", None),
        ("Kitty: carregamento da configuração", ["kitty", "+runpy", "from kitty.config import load_config; load_config(__import__('os').path.expanduser('~/.config/kitty/kitty.conf'))"], "shell", None),
        ("Zoxide: navegação para rice", ["zoxide", "query", "rice"], "shell", None),
        ("rice --help", [str(repo / "rice"), "--help"], "shell", None),
        ("rice-terminal status", ["rice-terminal", "status"], "shell", None),
        ("rice terminal status", [str(repo / "rice"), "terminal", "status"], "shell", None),
    ]

if mode in ("all", "plugins"):
    cases += [
        ("Starship: geração do prompt", ["starship", "prompt"], "plugins", {"STARSHIP_CONFIG": starship_config}),
        ("Atuin: inicialização do Fish", ["fish", "-c", "atuin init fish --disable-up-arrow >/dev/null"], "plugins", None),
        ("Atuin: versão", ["atuin", "--version"], "plugins", None),
        ("Mise: versão", ["mise", "--version"], "plugins", None),
        ("Mise: ambiente do diretório", ["mise", "env"], "plugins", None),
        ("Zoxide: consulta", ["zoxide", "query", "--list"], "plugins", None),
        ("FZF: versão", ["fzf", "--version"], "plugins", None),
        ("Delta: versão", ["delta", "--version"], "plugins", None),
    ]

if mode in ("all", "completion"):
    cases += [
        ("Carapace: versão", ["carapace", "--version"], "completion", None),
        ("Carapace: completion de mise", ["carapace", "mise", "fish", "mise "], "completion", None),
        ("Fish: completion de git", ["fish", "-c", "complete -C 'git ' >/dev/null"], "completion", None),
        ("Fish: carregamento das completions do RICE", ["fish", "-i", "-c", "complete -C 'mise ' >/dev/null"], "completion", None),
    ]

results = [measure(*case) for case in cases]
payload = {
    "phase": "measurement",
    "mode": mode,
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "runs_per_command": runs,
    "hyperfine": shutil.which("hyperfine"),
    "note": "Os tempos incluem a criação do processo. Resultados gravados fora do repositório.",
    "results": results,
}

if shutil.which("hyperfine"):
    hf_commands = []
    for result in results:
        if result["status"] == "measured" and result["group"] == "shell" and result["name"].startswith("Fish interativo"):
            hf_commands.append("fish -i -c exit")
    if hf_commands:
        hf_out = out.with_suffix(".hyperfine.json")
        subprocess.run(
            ["hyperfine", "--warmup", "3", "--runs", str(max(runs, 10)), "--export-json", str(hf_out), *hf_commands],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        payload["hyperfine_export"] = str(hf_out)

out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

print(f"Resultados: {out}")
print(f"{'Medição':48} {'mediana':>10} {'média':>10} {'p95':>10}")
for result in results:
    if result["status"] != "measured":
        print(f"{result['name']:48} {'indisponível':>10}")
        continue
    print(f"{result['name']:48} {result['median_ms']:8.2f}ms {result['mean_ms']:8.2f}ms {result['p95_ms']:8.2f}ms")

fish = next((r for r in results if r["name"] == "Fish interativo" and r["status"] == "measured"), None)
if fish:
    limit = 150
    state = "dentro" if fish["median_ms"] < limit else "acima"
    print(f"\nFish interativo: mediana de {fish['median_ms']} ms, {state} da referência de {limit} ms.")
PY
