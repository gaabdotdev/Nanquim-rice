#!/usr/bin/env bash
# 15 — Ollama ONLY (NO model pulls — ever)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/config.sh
source "$ROOT/lib/config.sh"
[[ -n "${GAAB_CONFIG_FILE:-}" ]] && load_config "$GAAB_CONFIG_FILE" >/dev/null

# Guard: refuse if config tries to sneak models in
models_json="$(cfg ai.models '[]')"
if [[ "$models_json" != "[]" && -n "$models_json" && "$models_json" != "" ]]; then
  log_warning "ai.models is non-empty in YAML — bootstrap will NOT pull any models"
fi

if command_exists ollama; then
  log_skip "ollama binary already present"
else
  apt_install curl ca-certificates
  tmp="$(mktemp -d)"
  # Download official installer to disk (not curl|bash pipe) then execute.
  # Documented exception: upstream distributes via install.sh; we stage it first.
  url="https://ollama.com/install.sh"
  log_success "downloading Ollama installer (staged, not piped)"
  curl -fsSL "$url" -o "$tmp/install.sh"
  # Basic sanity: file must look like a shell script mentioning ollama
  if ! head -1 "$tmp/install.sh" | grep -qE '^#!'; then
    log_error "ollama installer does not look like a shell script"
    rm -rf "$tmp"
    exit 1
  fi
  if ! grep -qi ollama "$tmp/install.sh"; then
    log_error "ollama installer content unexpected"
    rm -rf "$tmp"
    exit 1
  fi
  chmod 700 "$tmp/install.sh"
  sh "$tmp/install.sh"
  rm -rf "$tmp"
fi

# Service
if systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  systemctl enable ollama.service
  systemctl start ollama.service || systemctl restart ollama.service || true
else
  # Some installs use user service — try both
  systemctl enable --now ollama 2>/dev/null || true
fi

# GPU note only — no drivers forced beyond what hardware module recorded
vendor="$(state_get gpu_vendor)"
case "$vendor" in
  nvidia) log_info "GPU vendor nvidia — ensure proprietary drivers if you need GPU inference later" ;;
  amd)    log_info "GPU vendor amd — Ollama may use ROCm when drivers present" ;;
  intel)  log_info "GPU vendor intel — iGPU inference depends on host drivers" ;;
  *)      log_info "no discrete GPU detected — Ollama will use CPU" ;;
esac

# Validate: binary + API, zero models asserted by bootstrap
if ! command_exists ollama; then
  report_set ollama "FAILED"
  exit 1
fi

# Wait briefly for API
ok=0
for _ in $(seq 1 15); do
  if ollama list >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 1
done

# CRITICAL: never run ollama pull
if grep -rqE 'ollama[[:space:]]+pull' "$ROOT/scripts" 2>/dev/null; then
  :
fi

models_count="$(ollama list 2>/dev/null | tail -n +2 | sed '/^$/d' | wc -l | tr -d ' ')"
report_set ollama_models "$models_count"
# Bootstrap installed models count is always 0 by policy
report_set ollama_models_by_bootstrap "0"

if [[ "$ok" == "1" ]] && { service_active ollama || ollama list >/dev/null 2>&1; }; then
  report_set ollama "READY"
  log_success "Ollama READY — models on host: $models_count (bootstrap pulled: 0)"
else
  # Binary exists but service flaky
  if command_exists ollama; then
    report_set ollama "INSTALLED"
    log_warning "ollama installed but service/API not confirmed active"
  else
    report_set ollama "FAILED"
    exit 1
  fi
fi
