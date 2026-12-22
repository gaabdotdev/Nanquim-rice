#!/usr/bin/env python3
"""Testes de integração da RICE Island em execução no Hyprland.

Usa o IPC do Quickshell para solicitar estados e ler a geometria real.
Os comandos de interação enviados por IPC exercitam os controladores;
as interações reais de ponteiro e teclado são registradas separadamente.
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ISLAND = Path(__file__).resolve().parents[2]
ENTRY = ISLAND / "shell.qml"
RESULTS: list[dict] = []


def ipc(function: str, *arguments: str):
    completed = subprocess.run(
        ["qs", "-p", str(ENTRY), "ipc", "call", "island", function, *arguments],
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    text = completed.stdout.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def status() -> dict:
    return ipc("status")


def record(name: str, ok: bool, detail=None) -> None:
    RESULTS.append({"name": name, "result": "PASS" if ok else "FAIL", "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" — {json.dumps(detail, ensure_ascii=False)}" if detail is not None and not ok else ""))


def wait_settled(timeout: float = 2.0) -> dict:
    deadline = time.monotonic() + timeout
    current = status()
    while time.monotonic() < deadline:
        current = status()
        if not current["state"]["isAnimating"] and current["state"]["currentState"] == current["state"]["targetState"]:
            return current
        time.sleep(0.03)
    return current


def near(value: float, expected: float, tolerance: float = 0.6) -> bool:
    return abs(value - expected) <= tolerance


def geometry_checks() -> None:
    ipc("reset")
    idle = wait_settled()
    g = idle["geometry"]
    screen = idle["screen"]
    record("IDLE 30 × 30", near(g["width"], 30) and near(g["height"], 30) and near(g["radius"], 15), g)
    record("IDLE centralizado", near(g["centerX"], screen["logicalWidth"] / 2), g)
    record("IDLE margem superior de 15 px", near(g["y"], 15), g)
    region = idle["inputRegion"]
    record("hitbox IDLE 44 × 44", near(region["width"], 44) and near(region["height"], 44), region)
    record("janela única com namespace rice-island", idle["window"]["surfaces"] == 1 and idle["window"]["namespace"] == "rice-island")
    record("IDLE sem foco de teclado", idle["window"]["keyboardFocus"] == "none")
    record("zona exclusiva ignorada", idle["window"]["exclusionMode"] == "ignore")

    ipc("state", "compact")
    compact = wait_settled()
    g = compact["geometry"]
    limit = min(420, max(30, screen["logicalWidth"] - 30))
    record("COMPACT acompanha o conteúdo, até 420 × 36", 30 < g["width"] <= limit + 0.6 and near(g["height"], 36) and near(g["radius"], 18), g)
    record("COMPACT centralizado", near(g["centerX"], screen["logicalWidth"] / 2), g)
    record("COMPACT margem superior de 15 px", near(g["y"], 15), g)
    record("COMPACT sem foco de teclado", compact["window"]["keyboardFocus"] == "none")
    record("região de entrada de COMPACT igual à cápsula", near(compact["inputRegion"]["width"], g["width"]), compact["inputRegion"])

    ipc("state", "expanded")
    expanded = wait_settled()
    g = expanded["geometry"]
    expected_width = min(600, max(30, screen["logicalWidth"] - 30))
    record("EXPANDED largura = min(600, largura da tela - 30)", near(g["width"], expected_width), g)
    record("EXPANDED centralizado", near(g["centerX"], screen["logicalWidth"] / 2), g)
    record("EXPANDED margem superior de 15 px", near(g["y"], 15), g)
    record("EXPANDED respeita margem inferior", g["y"] + g["height"] <= screen["logicalHeight"] - 15 + 0.6, g)
    record("EXPANDED com foco de teclado sob demanda", expanded["window"]["keyboardFocus"] == "ondemand")
    record("mesma superfície nos três estados", expanded["pid"] == idle["pid"] == compact["pid"])


def transition_checks() -> None:
    directions = [
        ("idle", "compact", "IDLE->COMPACT"),
        ("compact", "idle", "COMPACT->IDLE"),
        ("compact", "expanded", "COMPACT->EXPANDED"),
        ("expanded", "compact", "EXPANDED->COMPACT"),
        ("idle", "expanded", "IDLE->EXPANDED"),
        ("expanded", "idle", "EXPANDED->IDLE"),
    ]
    ipc("reset")
    wait_settled()
    for start, end, name in directions:
        ipc("state", start)
        wait_settled()
        response = ipc("state", end)
        final = wait_settled()
        ok = final["state"]["currentState"] == end.upper() and near(final["geometry"]["width"], final["geometry"]["targetWidth"])
        record(f"transição {name}", ok, {"response": response, "state": final["state"]})

    ipc("reset")
    wait_settled()
    before = status()["state"]["transitionCount"]
    ipc("state", "idle")
    after = status()
    record("idempotência no estado atual", after["state"]["transitionCount"] == before and after["state"]["lastResult"] == "idempotent", after["state"])

    invalid = ipc("request", "HIDDEN")
    record("estado inválido rejeitado em execução", isinstance(invalid, dict) and invalid.get("ok") is False, invalid)


def motion_checks() -> None:
    ranges = {
        "IDLE->COMPACT": (200, 240),
        "COMPACT->IDLE": (180, 220),
        "COMPACT->EXPANDED": (260, 320),
        "EXPANDED->COMPACT": (220, 280),
        "IDLE->EXPANDED": (320, 380),
        "EXPANDED->IDLE": (280, 350),
    }
    ipc("reducedMotion", "0")
    ipc("sampleStart")
    for start, end in [("idle", "compact"), ("compact", "idle"), ("idle", "expanded"),
                       ("expanded", "compact"), ("compact", "expanded"), ("expanded", "idle")]:
        ipc("state", start)
        wait_settled()
        ipc("state", end)
        wait_settled()
        time.sleep(0.05)
    samples = ipc("sampleStop")["samples"]
    intervals = [s["frameTime"] * 1000 for s in samples if s["frameTime"] > 0]
    if intervals:
        ordered = sorted(intervals)
        record(
            "cadência de quadros registrada",
            True,
            {"samples": len(samples), "median_ms": round(statistics.median(intervals), 2),
             "p95_ms": round(ordered[int(len(ordered) * 0.95) - 1], 2), "max_ms": round(max(intervals), 2)},
        )
        print("  frame pacing:", RESULTS[-1]["detail"])

    # Interrupção: a geometria deve continuar a partir do valor atual.
    ipc("reset")
    wait_settled()
    ipc("sampleStart")
    ipc("state", "expanded")
    time.sleep(0.12)
    middle = status()["geometry"]
    ipc("state", "idle")
    time.sleep(0.02)
    after = status()["geometry"]
    ipc("state", "expanded")
    final = wait_settled()
    interrupted = ipc("sampleStop")["samples"]
    jumps = []
    for previous, current in zip(interrupted, interrupted[1:]):
        if abs(current["width"] - previous["width"]) > 160 or abs(current["height"] - previous["height"]) > 120:
            jumps.append([previous, current])
    record("interrupção mantém geometria contínua entre quadros", not jumps, jumps[:3])
    record("interrupção termina no destino solicitado", final["state"]["currentState"] == "EXPANDED" and near(final["geometry"]["width"], 600), final["geometry"])
    record("interrupção contabilizada", final["state"]["interruptionCount"] >= 2, final["state"])
    record("geometria intermediária observada antes do redirecionamento", 30 < middle["width"] < 600, middle)
    record("redirecionamento parte de dimensão intermediária", 30 < after["width"] < 600, after)

    observed = {}
    for start, end in [("idle", "compact"), ("compact", "idle"), ("idle", "expanded"),
                       ("expanded", "compact"), ("compact", "expanded"), ("expanded", "idle")]:
        ipc("state", start)
        wait_settled()
        ipc("state", end)
        duration = status()["geometry"]["lastDuration"]
        name = f"{start.upper()}->{end.upper()}"
        observed[name] = duration
        low, high = ranges[name]
        record(f"duração {name} entre {low} e {high} ms", low <= duration <= high, duration)
    print("  durações:", observed)


def interaction_checks() -> None:
    ipc("reset")
    wait_settled()
    ipc("click")
    state = wait_settled()
    record("clique programático em IDLE abre EXPANDED", state["state"]["currentState"] == "EXPANDED", state["state"])
    ipc("click")
    state = wait_settled()
    record("clique dentro de EXPANDED mantém EXPANDED", state["state"]["currentState"] == "EXPANDED", state["state"])
    ipc("escapeKey")
    state = wait_settled()
    record("Escape programático recolhe EXPANDED", state["state"]["currentState"] == "IDLE", state["state"])

    ipc("scroll", "120")
    state = wait_settled()
    record("rolagem para baixo em IDLE abre EXPANDED", state["state"]["currentState"] == "EXPANDED", state["state"])
    ipc("scroll", "-120")
    state = wait_settled()
    record("rolagem para cima em EXPANDED recolhe", state["state"]["currentState"] == "IDLE", state["state"])

    ipc("scroll", "10")
    state = status()
    record("rolagem abaixo do limiar é ignorada", state["state"]["targetState"] == "IDLE", state["interaction"])

    ipc("state", "expanded")
    wait_settled()
    ipc("outside")
    state = wait_settled()
    record("clique externo programático recolhe EXPANDED", state["state"]["currentState"] == "IDLE", state["state"])


def event_checks() -> None:
    ipc("reset")
    wait_settled()
    for volume in range(10, 101, 10):
        ipc("event", json.dumps({"type": "volume.changed", "priority": "NORMAL", "duration": 5000, "payload": {"volume": volume}}))
    state = wait_settled()
    active = state["events"]["activeEvent"] or {}
    record("dez alterações de volume agrupadas", state["events"]["coalescedCount"] == 9 and active.get("updates") == 10, state["events"])
    record("volume agrupado mostra o último valor", (active.get("payload") or {}).get("volume") == 100, active)
    record("evento de volume leva a COMPACT", state["state"]["currentState"] == "COMPACT", state["state"])

    ipc("reset")
    ipc("event", json.dumps({"type": "device.connected", "duration": 600, "payload": {"title": "Dispositivo conectado"}}))
    time.sleep(0.25)
    record("evento de dispositivo exibido em COMPACT", status()["state"]["targetState"] == "COMPACT")
    time.sleep(1.0)
    state = wait_settled()
    record("retorno automático a IDLE após o evento", state["state"]["currentState"] == "IDLE" and state["events"]["activeEvent"] is None, state["state"])

    ipc("simulate", "notification:NORMAL:10000")
    wait_settled()
    ipc("state", "expanded")
    wait_settled()
    ipc("collapse")
    state = wait_settled()
    record("fechar EXPANDED com evento ativo retorna a COMPACT", state["state"]["currentState"] == "COMPACT", state["state"])
    ipc("cancel", "")
    state = wait_settled()
    record("cancelar evento retorna a IDLE", state["state"]["currentState"] == "IDLE", state["state"])


def reduced_motion_checks() -> None:
    ipc("reset")
    wait_settled()
    ipc("reducedMotion", "1")
    ipc("state", "expanded")
    time.sleep(0.08)
    state = status()
    record("movimento reduzido chega imediatamente a EXPANDED", state["state"]["currentState"] == "EXPANDED" and near(state["geometry"]["width"], 600), state["geometry"])
    ipc("reducedMotion", "0")
    ipc("reset")
    wait_settled()


def stress_checks() -> None:
    ipc("reset")
    wait_settled()
    sequence = ["compact", "expanded", "idle", "expanded", "compact", "idle"]
    started = time.monotonic()
    for index in range(100):
        ipc("request", sequence[index % len(sequence)])
        time.sleep(0.04)
    state = wait_settled(3)
    elapsed = time.monotonic() - started
    g = state["geometry"]
    target = state["state"]["targetState"]
    expected = {"IDLE": 30, "COMPACT": g["width"], "EXPANDED": 600}[target]
    compact_ok = target != "COMPACT" or (30 < g["width"] <= 420.6 and near(g["height"], 36))
    record(
        "100 transições consecutivas terminam no destino",
        state["state"]["currentState"] == target and not state["state"]["isAnimating"] and near(g["width"], expected) and compact_ok,
        {"state": state["state"], "geometry": g, "seconds": round(elapsed, 2)},
    )
    print(f"  100 transições em {elapsed:.2f} s; transições registradas: {state['state']['transitionCount']}")
    ipc("reset")
    wait_settled()


def main() -> int:
    try:
        status()
    except Exception as exc:  # noqa: BLE001
        print(f"BLOCKED integração: a RICE Island não respondeu ao IPC: {exc}")
        return 3
    for suite in (geometry_checks, transition_checks, motion_checks, interaction_checks, event_checks, reduced_motion_checks, stress_checks):
        suite()
    failed = [item for item in RESULTS if item["result"] != "PASS"]
    output = ISLAND / "tests" / "integration" / "last-runtime-results.json"
    output.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT integration: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
