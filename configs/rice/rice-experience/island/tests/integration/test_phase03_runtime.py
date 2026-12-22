#!/usr/bin/env python3
"""Integração da Fase 03 com a RICE Island em execução.

Os eventos usados aqui são enviados por IPC. As ações testadas são recusadas
pela lista de ações permitidas ou pela validação, portanto não alteram volume,
brilho, perfil de energia nem conectividade.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ISLAND = Path(__file__).resolve().parents[2]
ENTRY = ISLAND / "shell.qml"
RESULTS: list[dict] = []
TABS = ["inicio", "conectividade", "midia", "sistema", "atividade"]


def ipc(function: str, *arguments: str):
    completed = subprocess.run(["qs", "-p", str(ENTRY), "ipc", "call", "island", function, *arguments],
                               text=True, capture_output=True, timeout=10, check=False)
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip())
    text = completed.stdout.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def status() -> dict:
    return ipc("status")


def record(name: str, ok: bool, detail=None, status_name: str | None = None) -> None:
    result = status_name or ("PASS" if ok else "FAIL")
    RESULTS.append({"name": name, "result": result, "detail": detail})
    print(f"{result} {name}" + (f" — {json.dumps(detail, ensure_ascii=False, default=str)[:300]}" if result != "PASS" and detail is not None else ""))


def settled(timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    current = status()
    while time.monotonic() < deadline:
        current = status()
        geometry = current["geometry"]
        if (not current["state"]["isAnimating"] and current["state"]["currentState"] == current["state"]["targetState"]
                and abs(geometry["height"] - geometry["targetHeight"]) < 0.6):
            return current
        time.sleep(0.03)
    return current


def event(event_type: str, payload: dict, **extra) -> dict:
    body = {"type": event_type, "payload": payload, "origin": "test"}
    body.update(extra)
    return ipc("event", json.dumps(body))


def reset() -> None:
    ipc("reset")
    settled()


def tab() -> str:
    return status()["navigation"]["activeTab"]


def main() -> int:
    try:
        initial = status()
    except Exception as exc:  # noqa: BLE001
        print(f"BLOCKED integração da Fase 03: {exc}")
        return 3

    record("versão 0.3.0 em execução", initial.get("version") == "0.3.0", initial.get("version"))
    record("adaptador da plataforma conectado", initial["platform"]["connected"], initial["platform"])

    # Tabs
    reset()
    ipc("click")
    state = settled()
    record("clique em IDLE abre o estado expandido na tab Início",
           state["state"]["targetState"] == "EXPANDED" and state["navigation"]["activeTab"] == "inicio"
           and state["navigation"]["expansionOrigin"] == "IDLE",
           {"state": state["state"]["targetState"], "navigation": state["navigation"]})
    record("largura expandida próxima de 600 px", abs(state["geometry"]["width"] - min(600, state["screen"]["logicalWidth"] - 30)) < 0.6, state["geometry"]["width"])

    heights = {}
    for name in TABS:
        response = ipc("tab", name)
        current = settled()
        heights[name] = current["geometry"]["height"]
        record(f"tab {name} selecionável", response.get("ok") is True and current["navigation"]["activeTab"] == name
               and current["state"]["targetState"] == "EXPANDED", {"response": response, "tab": current["navigation"]["activeTab"]})
    record("altura expandida respeita a margem inferior",
           all(height <= current["screen"]["logicalHeight"] - 30 + 0.6 for height in heights.values()), heights)
    unknown = ipc("tab", "launcher")
    record("tab desconhecida é recusada", unknown.get("ok") is False and tab() == "atividade", unknown)
    ipc("tab", "inicio")
    record("tab Início acessível a partir de outra tab", settled()["navigation"]["activeTab"] == "inicio")
    ipc("tab", "midia")
    media_state = settled()
    record("tab Mídia mostra a capa compartilhada", media_state["artwork"]["visible"] and media_state["artwork"]["size"] > 100
           and media_state["artwork"]["y"] >= 100, media_state["artwork"])
    record("contexto legado da tab Mídia", media_state["expandedContext"] == "media", media_state["expandedContext"])

    # Eventos durante a navegação
    event("notification.received", {"title": "Pendente durante navegação", "body": "Teste", "urgency": 1, "notificationId": 31001}, duration=4000)
    time.sleep(0.3)
    state = status()
    record("notificação recebida com o painel aberto não troca a tab",
           state["state"]["targetState"] == "EXPANDED" and state["navigation"]["activeTab"] == "midia", state["navigation"])
    record("notificação pendente indicada na tab Atividade",
           state["navigation"]["pendingEvents"] >= 1 and state["navigation"]["pendingTab"] == "atividade", state["navigation"])
    event("battery.critical", {"title": "Bateria crítica", "percentage": 3}, duration=4000)
    time.sleep(0.3)
    state = status()
    record("evento crítico não troca a tab ativa", state["navigation"]["activeTab"] == "midia" and state["state"]["targetState"] == "EXPANDED", state["navigation"])
    ipc("tab", "atividade")
    state = settled()
    record("abrir a tab Atividade limpa a notificação pendente dessa tab",
           state["navigation"]["pendingByTab"].get("atividade", 0) == 0, state["navigation"])
    record("evento crítico pendente em Sistema continua indicado",
           state["navigation"]["pendingByTab"].get("sistema", 0) == 1 and state["navigation"]["pendingCritical"], state["navigation"])
    ipc("tab", "sistema")
    state = settled()
    record("abrir a tab Sistema limpa o evento crítico pendente", state["navigation"]["pendingEvents"] == 0, state["navigation"])
    ipc("tab", "midia")
    settled()

    ipc("escapeKey")
    settled()

    # Expansão contextual
    cases = [
        ("media.track.changed", {"title": "Faixa contextual", "playing": True}, "midia"),
        ("audio.volume.changed", {"volume": 33, "muted": False}, "sistema"),
        ("notification.received", {"title": "Notificação contextual", "urgency": 1, "notificationId": 31002}, "atividade"),
        ("network.disconnected", {"title": "Conexão de rede perdida"}, "conectividade"),
    ]
    for event_type, payload, expected in cases:
        reset()
        event(event_type, payload, duration=6000)
        compact = settled()
        ipc("click")
        state = settled()
        record(f"expansão a partir de {event_type} abre {expected}",
               compact["state"]["targetState"] == "COMPACT" and state["state"]["targetState"] == "EXPANDED"
               and state["navigation"]["activeTab"] == expected,
               {"compact": compact["state"]["targetState"], "tab": state["navigation"]["activeTab"]})
        if expected == "atividade":
            record("notificação selecionada abre seus detalhes", state["navigation"]["detailEventId"] != "", state["navigation"])
        ipc("tab", "inicio")
        record(f"Início acessível depois da expansão por {event_type}", tab() == "inicio")

    reset()
    ipc("mediaShow", "expanded")
    state = settled()
    record("exibição expandida de mídia abre a tab Mídia", state["navigation"]["activeTab"] == "midia", state["navigation"])

    # Providers
    reset()
    ipc("systemRefresh")
    time.sleep(2.5)
    system = ipc("systemStatus")["system"]
    connectivity = system["connectivity"]
    record("conectividade lida do provider", connectivity["available"] and not connectivity["loading"], connectivity)
    record("Ethernet reflete a interface real", any(item["device"] for item in connectivity["ethernet"]) or not connectivity["available"], connectivity["ethernet"])
    if not connectivity["wifiHardware"]:
        record("Wi-Fi sem hardware apresentado como indisponível", connectivity["wifiMessage"] != "", connectivity["wifiMessage"])
    if not connectivity["bluetoothAdapter"]:
        record("Bluetooth sem adaptador apresentado como indisponível", connectivity["bluetoothMessage"] != "", connectivity["bluetoothMessage"])
    record("dispositivos de áudio lidos", system["audio"]["available"] and len(system["audio"]["sinks"]) > 0, system["audio"])
    record("brilho lido do provider disponível", system["brightness"]["available"] and system["brightness"]["percent"] is not None, system["brightness"])
    record("energia lida do provider", system["power"]["available"], system["power"])
    if not system["power"]["batteryPresent"]:
        record("bateria ausente apresentada como indisponível", system["power"]["batteryMessage"] != "", system["power"]["batteryMessage"])
    activity = system["activity"]
    record("atividade lê jobs e benchmarks", activity["jobsAvailable"] and activity["benchmarks"] >= 0 and not activity["loading"], activity)
    record("downloads sem provider apresentados como indisponíveis", activity["downloadsAvailable"] is False, activity)
    record("agentes externos sem provider apresentados como indisponíveis", activity["agentsAvailable"] is False, activity)

    # Ações recusadas
    for label, body in [
        ("ação fora da lista permitida", {"action": "shell.exec", "params": {"command": "id"}}),
        ("perfil de energia sem confirmação", {"action": "power.profile", "params": {"profile": "balanced"}}),
        ("brilho fora do intervalo", {"action": "brightness.set", "params": {"value": 150}}),
        ("rede Wi-Fi protegida sem perfil salvo", {"action": "wifi.connect", "params": {"ssid": "Rede sem perfil", "saved": False}}),
    ]:
        ipc("systemAction", json.dumps(body))
        time.sleep(0.8)
        feedback = ipc("systemStatus")["system"]["feedback"]
        record(f"{label} é recusada com feedback", feedback.get("action") == body["action"] and feedback.get("ok") is False, feedback)

    # Eventos
    reset()
    before = status()["events"]
    for value in range(25):
        event("audio.volume.changed", {"volume": value, "muted": False})
    state = settled()
    record("25 alterações de volume coalescidas", state["events"]["coalescedCount"] - before["coalescedCount"] >= 24
           and (state["events"]["activeEvent"] or {}).get("payload", {}).get("volume") == 24, state["events"]["coalescedCount"])

    reset()
    event("battery.critical", {"title": "Bateria crítica", "percentage": 2}, duration=6000)
    event("notification.received", {"title": "Notificação posterior", "urgency": 1, "notificationId": 31003}, duration=6000)
    state = settled()
    active = state["events"]["activeEvent"] or {}
    record("notificação mais recente não substitui evento crítico", active.get("type") == "battery.critical" and active.get("priorityClass") == "P0", active)
    classes = {item["type"]: item["priorityClass"] for item in state["events"]["activity"]}
    record("atividade registra a classe de prioridade", classes.get("battery.critical") == "P0" and classes.get("notification.received") in {"P1", "P2"}, classes)

    reset()
    for index in range(5):
        event("notification.received", {"title": "Aviso repetido", "source": "Teste", "urgency": 0, "notificationId": 31100 + index}, duration=1500)
    state = status()
    repeated = [item for item in state["events"]["activity"] if item["title"] == "Aviso repetido"]
    record("notificações semelhantes agrupadas na atividade", state["events"]["groupedCount"] >= 4 and len(repeated) == 1 and repeated[0]["count"] == 5,
           {"grouped": state["events"]["groupedCount"], "items": repeated})

    reset()
    started = time.monotonic()
    for index in range(200):
        event("job.progress", {"jobId": "carga", "progress": index % 100, "title": "Job de carga"})
    elapsed = time.monotonic() - started
    state = status()
    progress = [item for item in state["events"]["activity"] if item["type"] == "job.progress"]
    record("200 atualizações de progresso coalescidas em uma entrada", len(progress) == 1 and state["events"]["queuedCount"] == 0,
           {"entries": len(progress), "queue": state["events"]["queuedCount"], "seconds": round(elapsed, 2)})
    record("alta frequência de eventos processada sem travar o IPC", elapsed < 30, round(elapsed, 2))

    # Movimento reduzido
    reset()
    ipc("reducedMotion", "1")
    ipc("request", "EXPANDED")
    time.sleep(0.1)
    state = status()
    record("movimento reduzido chega ao estado expandido sem animação", state["state"]["currentState"] == "EXPANDED", state["state"])
    ipc("tab", "sistema")
    time.sleep(0.1)
    state = status()
    record("movimento reduzido ajusta a altura da tab sem animação", abs(state["geometry"]["height"] - state["geometry"]["targetHeight"]) < 0.6, state["geometry"])
    ipc("reducedMotion", "0")

    # Resolução
    reset()
    ipc("request", "EXPANDED")
    state = settled()
    record("painel expandido permanece dentro da tela", state["geometry"]["y"] + state["geometry"]["height"] <= state["screen"]["logicalHeight"] - 15 + 0.6,
           {"geometry": state["geometry"], "screen": state["screen"]})

    # Escape
    ipc("escapeKey")
    state = settled()
    record("Escape recolhe o painel expandido", state["state"]["targetState"] != "EXPANDED", state["state"])

    # Recuperação do adaptador
    reset()
    children = subprocess.run(["pgrep", "-P", str(initial["pid"]), "-f", "bridge.py"], text=True, capture_output=True).stdout.split()
    if children:
        subscriptions = subprocess.run(["pgrep", "-P", children[0], "-x", "pactl"], text=True, capture_output=True).stdout.split()
        restarts_before = status()["platform"]["restarts"]
        os.kill(int(children[0]), signal.SIGTERM)
        time.sleep(0.4)
        down = status()
        record("adaptador encerrado marca os dados do sistema como indisponíveis",
               down["system"]["bridgeConnected"] is False and down["system"]["connectivity"]["available"] is False
               and down["state"]["currentState"] in {"IDLE", "COMPACT", "EXPANDED"}, down["system"]["connectivity"])
        deadline = time.monotonic() + 12
        recovered = None
        while time.monotonic() < deadline:
            current = status()
            if current["platform"]["connected"] and current["platform"]["restarts"] > restarts_before and current["system"]["updates"] > 0 \
                    and current["system"]["connectivity"]["available"] and not current["system"]["connectivity"]["stale"]:
                recovered = current
                break
            time.sleep(0.2)
        record("adaptador reiniciado recupera o estado do sistema", recovered is not None,
               status()["system"]["connectivity"])
        time.sleep(0.5)
        leftover = [pid for pid in subscriptions if Path(f"/proc/{pid}").exists()]
        record("assinatura de áudio do adaptador encerrado não permanece ativa", not leftover, leftover)
    else:
        record("adaptador reiniciado recupera o estado do sistema", False, "adaptador não encontrado", status_name="BLOCKED")

    reset()
    output = ISLAND / "tests" / "integration" / "last-phase03-results.json"
    output.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for item in RESULTS if item["result"] == "PASS")
    failed = sum(1 for item in RESULTS if item["result"] == "FAIL")
    other = len(RESULTS) - passed - failed
    print(f"RESULT phase03-runtime: {passed} passed, {failed} failed, {other} other")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
