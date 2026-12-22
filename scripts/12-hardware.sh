#!/usr/bin/env bash
# 12 — hardware detection → /var/lib/gaab-homelab/hardware.json + report keys
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"

out="$(state_dir)/hardware.json"
ensure_dir "$(state_dir)" 755

python3 - "$out" <<'PY'
import json, os, platform, subprocess, re, sys

def sh(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""

def cpu_model():
    for line in open("/proc/cpuinfo", errors="ignore"):
        if line.startswith("model name"):
            return line.split(":",1)[1].strip()
    return platform.processor() or "unknown"

def ram_gb():
    mem = 0
    for line in open("/proc/meminfo"):
        if line.startswith("MemTotal:"):
            mem = int(line.split()[1])  # kB
            break
    return round(mem / 1024 / 1024, 1)

def gpus():
    raw = sh("lspci -nn | grep -iE 'vga|3d|display'")
    items = []
    vendor = "none"
    for line in raw.splitlines():
        v = "unknown"
        if re.search(r"NVIDIA|10de:", line, re.I): v = "nvidia"; vendor = "nvidia"
        elif re.search(r"AMD|ATI|1002:", line, re.I): v = "amd"; vendor = "amd" if vendor=="none" else vendor
        elif re.search(r"Intel|8086:", line, re.I): v = "intel"; vendor = "intel" if vendor=="none" else vendor
        items.append({"line": line, "vendor": v})
    if not items:
        vendor = "none"
    return items, vendor

def disks():
    raw = sh("lsblk -d -o NAME,SIZE,TYPE,MODEL,TRAN -J")
    try:
        return json.loads(raw)
    except Exception:
        return {"blockdevices": []}

def nets():
    return sh("ip -br link").splitlines()

os_release = {}
if os.path.exists("/etc/os-release"):
    for line in open("/etc/os-release"):
        if "=" in line:
            k,v = line.rstrip().split("=",1)
            os_release[k] = v.strip().strip('"')

gpus_l, gpu_vendor = gpus()
data = {
    "hostname": sh("hostname"),
    "kernel": platform.release(),
    "debian": os_release.get("PRETTY_NAME", ""),
    "version_id": os_release.get("VERSION_ID", ""),
    "arch": platform.machine(),
    "cpu": cpu_model(),
    "ram_gb": ram_gb(),
    "gpus": gpus_l,
    "gpu_vendor": gpu_vendor,
    "disks": disks(),
    "networks": nets(),
}
path = sys.argv[1]
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
print(path)
PY

# Export report fields
python3 - "$out" <<'PY'
import json, os, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
base = os.environ.get("GAAB_STATE_DIR", "/var/lib/gaab-homelab") + "/report"
os.makedirs(base, exist_ok=True)
def w(name, val):
    open(os.path.join(base, name), "w", encoding="utf-8").write(str(val))
w("cpu", d.get("cpu", ""))
w("ram", f"{d.get('ram_gb', '')} GB")
w("gpu", ", ".join(g["line"] for g in d.get("gpus", [])) or "none")
w("gpu_vendor", d.get("gpu_vendor", "none"))
w("kernel", d.get("kernel", ""))
w("os", d.get("debian", ""))
w("host", d.get("hostname", ""))
PY

# GPU vendor hint for later modules
vendor="$(python3 -c 'import json;print(json.load(open("'"$out"'")).get("gpu_vendor","none"))')"
state_set gpu_vendor "$vendor"
report_set hardware "READY"
log_success "hardware report → $out (gpu_vendor=$vendor)"
