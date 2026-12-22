#!/usr/bin/env python3
"""Integração da Fase 02 com a RICE Island em execução.

Os eventos de volume e notificação usados aqui são enviados por IPC e não
alteram o volume real. Os comandos de reprodução não são enviados aos players.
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


def settled(timeout: float = 2.0) -> dict:
    deadline = time.monotonic() + timeout
    current = status()
    while time.monotonic() < deadline:
        current = status()
        if not current["state"]["isAnimating"] and current["state"]["currentState"] == current["state"]["targetState"]:
            return current
        time.sleep(0.03)
    return current


def event(event_type: str, payload: dict, **extra) -> dict:
    body = {"type": event_type, "payload": payload, "origin": "test"}
    body.update(extra)
    return ipc("event", json.dumps(body))


def active(state: dict) -> dict:
    return state["events"]["activeEvent"] or {}


def reset() -> None:
    ipc("reset")
    settled()


def main() -> int:
    try:
        status()
    except Exception as exc:  # noqa: BLE001
        print(f"BLOCKED integração da Fase 02: {exc}")
        return 3

    initial = status()
    record("adaptador da plataforma conectado", initial["platform"]["connected"], initial["platform"])
    media = initial["presentation"]["media"]
    record("estado do player disponível no modelo de apresentação", "available" in media, media)

    # Mídia compacta e expandida
    reset()
    if media.get("available"):
        ipc("mediaShow", "compact")
        time.sleep(0.6)
        state = settled()
        record("mídia real exibida em COMPACT", state["state"]["targetState"] == "COMPACT" and active(state).get("kind") == "media"
               and 30 < state["geometry"]["width"] <= 420.6 and abs(state["geometry"]["height"] - 36) < 0.6,
               {"state": state["state"]["targetState"], "event": active(state).get("type"), "geometry": state["geometry"]})
        record("capa da mídia carregada na cápsula", state["artwork"]["visible"] and (state["artwork"]["status"] == "ready" or not state["presentation"]["artwork"]["available"]),
               state["artwork"])
        compact_size = state["artwork"]["size"]

        ipc("click")
        time.sleep(0.12)
        middle = status()
        state = settled()
        record("clique na cápsula de mídia abre o player expandido", state["state"]["targetState"] == "EXPANDED" and state["expandedContext"] == "media",
               {"state": state["state"]["targetState"], "context": state["expandedContext"]})
        record("capa expandida maior que a capa compacta", state["artwork"]["size"] > compact_size and state["artwork"]["visible"], state["artwork"])
        record("capa permanece visível durante a expansão", middle["artwork"]["visible"] or middle["state"]["targetState"] != "EXPANDED", middle["artwork"])
        record("largura expandida respeita o limite de 600 px", state["geometry"]["width"] <= 600.6, state["geometry"]["width"])
        record("progresso da reprodução disponível", state["presentation"]["media"]["positionMs"] is not None, state["presentation"]["media"]["positionMs"])

        # Notificação durante expansão não fecha o painel
        event("notification.received", {"title": "Durante a expansão", "body": "Teste", "urgency": 1, "notificationId": 9001}, duration=1500)
        time.sleep(0.3)
        state = status()
        record("notificação durante o painel expandido não fecha o painel", state["state"]["targetState"] == "EXPANDED" and state["expandedContext"] == "media",
               {"state": state["state"]["targetState"], "outside": state["interaction"]["outsideClicks"]})

        ipc("lyricsOpen", "1")
        time.sleep(0.6)
        opened = settled()
        lyrics = opened["presentation"].get("lyrics", {})
        lyrics_available = lyrics.get("lines", 0) > 0 and lyrics.get("state") in {"synchronized", "static", "available"}
        if lyrics_available:
            record("seção de letras aberta aumenta a altura do painel", opened["geometry"]["height"] > state["geometry"]["height"], [state["geometry"]["height"], opened["geometry"]["height"]])
        else:
            record("seção de letras indisponível permanece oculta", abs(opened["geometry"]["height"] - state["geometry"]["height"]) < 0.6, {"lyrics": lyrics, "heights": [state["geometry"]["height"], opened["geometry"]["height"]]})
        ipc("lyricsOpen", "0")

        ipc("collapse")
        state = settled()
        record("fechar o player retorna a um estado coerente", state["state"]["currentState"] in {"COMPACT", "IDLE"}, state["state"])
    else:
        record("mídia real exibida em COMPACT", False, "nenhum player MPRIS disponível", status_name="BLOCKED")

    # Concorrência
    reset()
    event("media.track.changed", {"title": "Faixa de concorrência", "artist": "Artista", "playing": True}, duration=6000)
    settled()
    event("audio.volume.changed", {"volume": 61, "muted": False})
    state = settled()
    record("volume durante a música assume a cápsula", active(state).get("kind") == "volume" and active(state)["payload"].get("volume") == 61, active(state))
    deadline = time.monotonic() + 4
    returned = None
    while time.monotonic() < deadline:
        current = status()
        if active(current).get("kind") == "media":
            returned = current
            break
        time.sleep(0.05)
    record("após o volume, a música ainda relevante volta à cápsula", returned is not None and active(returned)["payload"].get("title") == "Faixa de concorrência",
           active(status()))

    reset()
    event("media.track.changed", {"title": "Faixa com notificação", "playing": True}, duration=6000)
    event("notification.received", {"title": "Notificação durante música", "body": "Corpo", "urgency": 1, "notificationId": 9002})
    state = settled()
    record("notificação durante a música é apresentada", active(state).get("kind") == "notification", active(state))

    reset()
    event("notification.received", {"title": "Notificação com volume", "urgency": 1, "notificationId": 9003}, duration=5000)
    event("audio.volume.changed", {"volume": 20, "muted": False})
    state = settled()
    record("volume durante a notificação é apresentado", active(state).get("kind") == "volume", active(state))

    reset()
    event("audio.mute.changed", {"volume": 20, "muted": True})
    state = settled()
    record("mute apresentado", active(state).get("kind") == "volume" and active(state)["payload"].get("muted") is True, active(state))

    # Volume durante recolhimento
    reset()
    ipc("state", "expanded")
    settled()
    ipc("collapse")
    event("audio.volume.changed", {"volume": 77, "muted": False})
    state = settled()
    record("volume durante o recolhimento termina em COMPACT", state["state"]["currentState"] == "COMPACT" and active(state)["payload"].get("volume") == 77,
           {"state": state["state"], "event": active(state)})

    # Evento durante animação interrompida
    reset()
    ipc("request", "EXPANDED")
    time.sleep(0.1)
    ipc("request", "IDLE")
    event("notification.received", {"title": "Durante interrupção", "urgency": 1, "notificationId": 9004}, duration=3000)
    state = settled()
    record("evento durante animação interrompida é apresentado", state["state"]["currentState"] == "COMPACT" and active(state)["payload"].get("title") == "Durante interrupção",
           {"state": state["state"], "event": active(state)})

    # Coalescing
    reset()
    for value in range(15):
        event("audio.volume.changed", {"volume": 30 + value, "muted": False})
    state = settled()
    record("15 alterações de volume agrupadas", state["events"]["coalescedCount"] == 14 and active(state).get("updates") == 15
           and active(state)["payload"].get("volume") == 44, state["events"])

    # Troca de faixa dentro da superfície
    reset()
    event("media.track.changed", {"title": "Primeira faixa", "playing": True}, duration=5000)
    settled()
    transitions_before = status()["state"]["transitionCount"]
    event("media.track.changed", {"title": "Segunda faixa", "playing": True}, duration=5000)
    state = settled()
    record("troca de faixa atualiza a cápsula sem nova transição", active(state)["payload"].get("title") == "Segunda faixa"
           and state["state"]["transitionCount"] == transitions_before and state["state"]["currentState"] == "COMPACT",
           {"transitions": [transitions_before, state["state"]["transitionCount"]], "event": active(state)})

    # Cem eventos
    reset()
    started = time.monotonic()
    for index in range(100):
        kind = index % 3
        if kind == 0:
            event("audio.volume.changed", {"volume": index % 101, "muted": False})
        elif kind == 1:
            event("notification.received", {"title": f"Evento {index}", "urgency": index % 3, "notificationId": 10000 + index}, duration=800)
        else:
            event("media.track.changed", {"title": f"Faixa {index}", "playing": True}, duration=800)
    elapsed = time.monotonic() - started
    state = status()
    record("cem eventos consecutivos mantêm a fila limitada", state["events"]["queuedCount"] <= 16 and state["events"]["receivedCount"] >= 100,
           {"queue": state["events"]["queuedCount"], "received": state["events"]["receivedCount"], "seconds": round(elapsed, 2)})
    record("cem eventos processados sem travar o IPC", elapsed < 30, round(elapsed, 2))

    # Eventos antigos
    reset()
    old = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 120)) + "+00:00"
    response = event("notification.received", {"title": "Evento antigo", "notificationId": 9500}, timestamp=old)
    state = status()
    record("evento antigo não é apresentado", active(state) == {} and state["state"]["targetState"] == "IDLE", response)

    # Mock Mode
    reset()
    ipc("simulate", "media:CRITICAL:4000")
    state = settled()
    record("Mock Mode de mídia preservado", active(state).get("kind") == "media" and active(state)["payload"].get("mock") is True, active(state))
    ipc("simulate", "notification:CRITICAL:4000")
    state = settled()
    record("Mock Mode de notificação preservado", active(state).get("kind") == "notification" and active(state)["payload"].get("mock") is True, active(state))

    # Conteúdo expandido demonstrativo da Fase 01
    reset()
    ipc("state", "expanded")
    state = settled()
    record("expansão sem contexto de mídia mantém o conteúdo da Fase 01", state["expandedContext"] == "overview", state["expandedContext"])

    # Reconexão do adaptador
    reset()
    children = subprocess.run(["pgrep", "-P", str(initial["pid"]), "-f", "bridge.py"], text=True, capture_output=True).stdout.split()
    if children:
        restarts_before = status()["platform"]["restarts"]
        os.kill(int(children[0]), signal.SIGTERM)
        deadline = time.monotonic() + 10
        recovered = None
        while time.monotonic() < deadline:
            current = status()
            if current["platform"]["connected"] and current["platform"]["restarts"] > restarts_before and current["presentation"]["mediaMessages"] > 0:
                recovered = current
                if current["presentation"]["media"]["available"] == media.get("available"):
                    break
            time.sleep(0.2)
        record("adaptador reinicia e reconecta após encerramento", recovered is not None and recovered["platform"]["connected"],
               recovered["platform"] if recovered else status()["platform"])
        record("estado da mídia recuperado após a reconexão", recovered is not None and recovered["presentation"]["media"]["available"] == media.get("available"),
               recovered["presentation"]["media"] if recovered else None)
        record("ilha continua no mesmo processo após a reconexão", status()["pid"] == initial["pid"])
    else:
        record("adaptador reinicia e reconecta após encerramento", False, "processo do adaptador não encontrado", status_name="BLOCKED")

    reset()
    output = ISLAND / "tests" / "integration" / "last-phase02-results.json"
    output.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    failed = [item for item in RESULTS if item["result"] == "FAIL"]
    passed = [item for item in RESULTS if item["result"] == "PASS"]
    print(f"RESULT phase02-runtime: {len(passed)} passed, {len(failed)} failed, {len(RESULTS) - len(passed) - len(failed)} other")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
