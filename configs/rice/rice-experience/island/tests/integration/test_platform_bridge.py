#!/usr/bin/env python3
"""Integração do adaptador da plataforma em um barramento D-Bus isolado.

Executa players MPRIS fictícios e um servidor de notificações fictício com
`dbus-run-session`. Os players reais e o mako da sessão não são alterados.
O volume real não é modificado.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ISLAND = Path(__file__).resolve().parents[2]
BRIDGE = ISLAND / "integrations" / "platform" / "bridge.py"
FAKE = ISLAND / "tests" / "fixtures" / "fake_mpris.py"
RESULTS: list[dict] = []


def record(name: str, ok: bool, detail=None, status: str | None = None) -> None:
    result = status or ("PASS" if ok else "FAIL")
    RESULTS.append({"name": name, "result": result, "detail": detail})
    print(f"{result} {name}" + (f" — {json.dumps(detail, ensure_ascii=False, default=str)[:400]}" if result != "PASS" and detail is not None else ""))


class Reader:
    def __init__(self, process: subprocess.Popen) -> None:
        self.process = process
        self.messages: list[dict] = []
        self.lock = threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for line in self.process.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            with self.lock:
                self.messages.append(message)

    def snapshot(self) -> list[dict]:
        with self.lock:
            return list(self.messages)

    def wait(self, predicate, timeout: float = 8.0, since: int = 0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for message in self.snapshot()[since:]:
                if predicate(message):
                    return message
            time.sleep(0.03)
        return None

    def count(self) -> int:
        return len(self.snapshot())


def send(process: subprocess.Popen, message) -> None:
    text = message if isinstance(message, str) else json.dumps(message)
    process.stdin.write(text + "\n")
    process.stdin.flush()


def media_is(player=None, title=None, status=None, available=None):
    def predicate(message):
        if message.get("kind") != "media":
            return False
        state = message.get("state") or {}
        if available is not None and bool(state.get("available")) != available:
            return False
        if player is not None and state.get("player") != player:
            return False
        if title is not None and state.get("track") != title:
            return False
        if status is not None and state.get("status") != status:
            return False
        return True
    return predicate


def event_is(event_type, **payload):
    def predicate(message):
        if message.get("kind") != "event":
            return False
        event = message.get("event") or {}
        if event.get("type") != event_type:
            return False
        body = event.get("payload") or {}
        return all(body.get(key) == value for key, value in payload.items())
    return predicate


def notify(summary: str, body: str, urgency: int = 1, replaces: int = 0, app: str = "Aplicativo de teste", icon: str = "") -> None:
    subprocess.run([
        "gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
        "--object-path", "/org/freedesktop/Notifications",
        "--method", "org.freedesktop.Notifications.Notify",
        app, str(replaces), icon, summary, body, "[]",
        "{'urgency': <byte %d>}" % urgency, "3000",
    ], capture_output=True, text=True, timeout=5, check=False)


def run_suite(cache: Path) -> None:
    env = os.environ.copy()
    env["XDG_CACHE_HOME"] = str(cache)
    fake = subprocess.Popen([sys.executable, "-u", str(FAKE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    fake_reader = Reader(fake)
    if not fake_reader.wait(lambda m: m.get("fake") == "ready", 10):
        record("players fictícios iniciados", False, fake.stderr.read() if fake.poll() is not None else "sem resposta")
        return
    record("players fictícios iniciados", True)

    bridge = subprocess.Popen([sys.executable, "-u", str(BRIDGE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    reader = Reader(bridge)

    initial = reader.wait(media_is(player="spotify", status="playing"), 10)
    record("player disponível reconhecido", initial is not None, reader.snapshot()[-3:])
    record("Spotify via MPRIS selecionado quando está tocando", initial is not None and initial["state"].get("identity") == "Spotify")
    players = [item["player"] for item in (initial or {}).get("state", {}).get("players", [])]
    record("múltiplos players listados", sorted(players) == ["outro.instance1", "spotify"], players)
    startup_events = [m for m in reader.snapshot() if m.get("kind") == "event" and m["event"]["type"] == "media.track.changed"]
    record("estado inicial não é anunciado como nova faixa", not startup_events, startup_events)

    lyrics = reader.wait(lambda m: m.get("kind") == "lyrics" and m.get("state") not in (None, "loading"), 20)
    record("consulta de letras termina em um estado definido", lyrics is not None and lyrics.get("state") in {"synchronized", "static", "available", "not_found", "unavailable", "error"}, lyrics)

    mark = reader.count()
    send(fake, "track spotify Nova faixa do Spotify")
    changed = reader.wait(event_is("media.track.changed", title="Nova faixa do Spotify"), since=mark)
    record("mudança de faixa gera media.track.changed", changed is not None)

    mark = reader.count()
    send(bridge, {"command": "pause", "request": "t-pause"})
    paused = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-pause", since=mark)
    record("pause enviado ao player", paused is not None and paused.get("ok") is True and fake_reader.wait(lambda m: m.get("call") == "Pause", 3) is not None, paused)
    record("pausa confirmada pelo estado do player", reader.wait(media_is(player="spotify", status="paused"), since=mark) is not None)
    record("mudança de reprodução gera media.playback.changed", reader.wait(event_is("media.playback.changed", status="paused"), since=mark) is not None)

    mark = reader.count()
    send(bridge, {"command": "play", "request": "t-play"})
    played = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-play", since=mark)
    record("play enviado ao player", played is not None and played.get("ok") is True, played)
    record("reprodução confirmada pelo estado do player", reader.wait(media_is(player="spotify", status="playing"), since=mark) is not None)

    mark = reader.count()
    send(bridge, {"command": "next", "request": "t-next"})
    nxt = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-next", since=mark)
    record("next enviado ao player", nxt is not None and nxt.get("ok") is True and reader.wait(media_is(title="Nova faixa do Spotify #3"), since=mark) is not None, nxt)

    mark = reader.count()
    send(bridge, {"command": "previous", "request": "t-prev"})
    prev = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-prev", since=mark)
    record("previous enviado ao player", prev is not None and prev.get("ok") is True and fake_reader.wait(lambda m: m.get("call") == "Previous", 3) is not None, prev)

    mark = reader.count()
    send(bridge, {"command": "seek", "request": "t-seek", "position_ms": 42000})
    seek = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-seek", since=mark)
    record("seek enviado com SetPosition", seek is not None and seek.get("ok") is True and fake_reader.wait(lambda m: str(m.get("call", "")).startswith("SetPosition:42000000"), 3) is not None, seek)
    record("seek gera media.position.updated", reader.wait(event_is("media.position.updated", position_ms=42000), since=mark) is not None)

    mark = reader.count()
    send(fake, "caps spotify 0 0")
    reader.wait(lambda m: m.get("kind") == "media" and (m.get("state") or {}).get("can_go_next") is False, since=mark)
    calls_before = len([m for m in fake_reader.snapshot() if m.get("call") == "Next"])
    send(bridge, {"command": "next", "request": "t-next-unsupported"})
    refused = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-next-unsupported", since=mark)
    time.sleep(0.2)
    calls_after = len([m for m in fake_reader.snapshot() if m.get("call") == "Next"])
    record("ação não oferecida pelo player é recusada sem envio", refused is not None and refused.get("ok") is False and calls_after == calls_before, refused)
    send(fake, "caps spotify 1 1")

    # Capas
    image = cache / "cover.png"
    try:
        from PIL import Image
        Image.new("RGB", (150, 83), (40, 60, 90)).save(image)
    except Exception:
        image = None
    if image:
        mark = reader.count()
        send(fake, f"artwork spotify file://{image}")
        art = reader.wait(lambda m: m.get("kind") == "artwork" and m.get("available") is True, 10, since=mark)
        record("capa local carregada", art is not None and Path(art.get("local_path") or "").is_file(), art)

        mark = reader.count()
        send(fake, "artwork spotify file:///caminho/inexistente/capa.png")
        invalid = reader.wait(lambda m: m.get("kind") == "artwork" and m.get("available") is False, 10, since=mark)
        record("capa inválida resulta em indisponibilidade", invalid is not None, invalid)
    else:
        record("capa local carregada", False, "Pillow indisponível", status="BLOCKED")

    mark = reader.count()
    send(fake, "artwork spotify ")
    missing = reader.wait(lambda m: m.get("kind") == "artwork" and m.get("available") is False, 10, since=mark)
    record("faixa sem capa informa indisponibilidade", missing is not None, missing)

    # Seleção manual
    mark = reader.count()
    send(bridge, {"command": "select-player", "player": "outro.instance1"})
    manual = reader.wait(media_is(player="outro.instance1"), since=mark)
    record("seleção manual do player", manual is not None, manual)
    send(bridge, {"command": "select-player", "player": ""})
    reader.wait(media_is(player="spotify"), since=mark)

    # Faixa sem artista
    mark = reader.count()
    send(fake, "track spotify Faixa sem artista")
    record("mudança para faixa seguinte observada", reader.wait(media_is(title="Faixa sem artista"), since=mark) is not None)

    # Notificações
    mark = reader.count()
    notify("Título normal", "Corpo da notificação")
    normal = reader.wait(event_is("notification.received", title="Título normal"), since=mark)
    record("notificação normal observada sem substituir o servidor", normal is not None and normal["event"]["payload"].get("body") == "Corpo da notificação", normal)
    notification_id = (normal or {}).get("event", {}).get("payload", {}).get("notificationId")

    mark = reader.count()
    notify("<b>Título urgente</b>", "Urgente &amp; importante", urgency=2)
    urgent = reader.wait(event_is("notification.received", urgency=2), since=mark)
    record("notificação urgente preserva a urgência", urgent is not None, urgent)
    record("marcação removida do conteúdo da notificação", urgent is not None and urgent["event"]["payload"].get("title") == "Título urgente" and urgent["event"]["payload"].get("body") == "Urgente & importante", urgent)

    if notification_id:
        mark = reader.count()
        notify("Título substituído", "Novo corpo", replaces=int(notification_id))
        replaced = reader.wait(event_is("notification.updated"), since=mark)
        record("notificação substituída gera notification.updated", replaced is not None and replaced["event"]["payload"].get("notificationId") == notification_id, replaced)

        mark = reader.count()
        subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
                        "--method", "org.freedesktop.Notifications.CloseNotification", str(notification_id)], capture_output=True, timeout=5, check=False)
        closed = reader.wait(event_is("notification.closed", notificationId=int(notification_id)), since=mark)
        record("encerramento gera notification.closed", closed is not None, closed)

    mark = reader.count()
    notify("Sem ícone", "Aplicativo sem ícone", icon="icone-inexistente-rice")
    no_icon = reader.wait(event_is("notification.received", title="Sem ícone"), since=mark)
    record("notificação sem ícone é aceita", no_icon is not None and no_icon["event"]["payload"].get("icon") is None, no_icon)

    mark = reader.count()
    notify("L" * 400, "C" * 900)
    long_text = reader.wait(lambda m: m.get("kind") == "event" and m["event"]["type"] == "notification.received" and str(m["event"]["payload"].get("title", "")).startswith("LLL"), since=mark)
    record("texto longo é limitado", long_text is not None and len(long_text["event"]["payload"]["title"]) <= 160 and len(long_text["event"]["payload"]["body"]) <= 240,
           {k: len(str(v)) for k, v in (long_text or {}).get("event", {}).get("payload", {}).items()})

    mark = reader.count()
    for index in range(30):
        notify(f"Rajada {index}", "evento em sequência")
    time.sleep(1.5)
    burst = [m for m in reader.snapshot()[mark:] if m.get("kind") == "event" and m["event"]["type"] == "notification.received" and str(m["event"]["payload"].get("title", "")).startswith("Rajada")]
    record("rajada de 30 notificações observada", len(burst) == 30, len(burst))

    # Encerramento e retorno do player
    mark = reader.count()
    send(fake, "quit spotify")
    switched = reader.wait(media_is(player="outro.instance1"), since=mark)
    record("encerramento do player ativo seleciona outro player disponível", switched is not None, switched)
    mark = reader.count()
    send(fake, "quit outro.instance1")
    gone = reader.wait(media_is(available=False), since=mark)
    record("sem players o estado fica indisponível", gone is not None, gone)
    record("desaparecimento do player gera evento", reader.wait(event_is("media.player.disappeared"), since=mark - 5) is not None)

    mark = reader.count()
    send(bridge, {"command": "play", "request": "t-no-player"})
    no_player = reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "t-no-player", since=mark)
    record("comando sem player é recusado", no_player is not None and no_player.get("ok") is False, no_player)

    mark = reader.count()
    send(fake, "start spotify")
    back = reader.wait(media_is(player="spotify"), since=mark)
    record("retorno do player é reconhecido", back is not None, back)

    audio = reader.wait(lambda m: m.get("kind") == "audio", 5)
    record("estado do áudio lido pela API local", audio is not None and "volume" in (audio.get("state") or {}), audio)

    services = {m.get("service"): m.get("available") for m in reader.snapshot() if m.get("kind") == "service"}
    record("disponibilidade do servidor de notificações informada", services.get("notifications") is True, services)
    record("disponibilidade do RICE Core informada", "rice-core" in services, services)

    bridge.stdin.close()
    try:
        bridge.wait(timeout=5)
        record("adaptador encerra quando a entrada é fechada", True)
    except subprocess.TimeoutExpired:
        bridge.kill()
        record("adaptador encerra quando a entrada é fechada", False)

    # Modo de simulação
    simulation_env = dict(env, RICE_ISLAND_SIMULATION="1")
    simulated = subprocess.Popen([sys.executable, "-u", str(BRIDGE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=simulation_env)
    sim_reader = Reader(simulated)
    calls_before = len([m for m in fake_reader.snapshot() if m.get("call")])
    send(simulated, {"command": "pause", "request": "sim"})
    result = sim_reader.wait(lambda m: m.get("kind") == "command-result" and m.get("request") == "sim")
    time.sleep(0.2)
    calls_after = len([m for m in fake_reader.snapshot() if m.get("call")])
    record("modo de simulação não envia comandos ao player", result is not None and result.get("simulated") is True and calls_after == calls_before, result)
    simulated.stdin.close()
    simulated.wait(timeout=5)

    send(fake, "exit")
    try:
        fake.wait(timeout=5)
    except subprocess.TimeoutExpired:
        fake.kill()


def main() -> int:
    if os.environ.get("RICE_ISLAND_ISOLATED_BUS") != "1":
        env = dict(os.environ, RICE_ISLAND_ISOLATED_BUS="1")
        completed = subprocess.run(["dbus-run-session", "--", sys.executable, __file__], env=env, check=False)
        return completed.returncode
    with tempfile.TemporaryDirectory(prefix="rice-island-test-") as directory:
        run_suite(Path(directory))
    output = ISLAND / "tests" / "integration" / "last-platform-results.json"
    output.write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    failed = [item for item in RESULTS if item["result"] == "FAIL"]
    passed = [item for item in RESULTS if item["result"] == "PASS"]
    print(f"RESULT platform: {len(passed)} passed, {len(failed)} failed, {len(RESULTS) - len(passed) - len(failed)} other")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
