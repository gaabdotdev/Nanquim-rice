# Design — Gaab Homelab Bootstrap v1

Date: 2026-09-12

## Decision

Single entry `install.sh` orchestrates numbered bash modules. Config intent in
YAML (stdlib-friendly subset parser). Idempotency via `/var/lib/gaab-homelab`
markers. No ISO, no host DBs, no Ollama model pulls.

## Spec source

User MegaBrain brief = approved RF/DoD (Phase 0.5 exception documented).
