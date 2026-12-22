#!/usr/bin/env python3
"""Adaptador da RICE Island para os serviços do sistema.

O processo conversa com a API local do RICE Core pelo socket JSON-RPC e observa
sinais do D-Bus e do PipeWire. Ele envia mensagens JSON, uma por linha, para a
saída padrão e recebe comandos JSON pela entrada padrão.

Mensagens enviadas:
  {"kind": "media", "state": {...}}
  {"kind": "artwork", "key": "...", "path": "...", "available": true}
  {"kind": "lyrics", "key": "...", "state": "...", ...}
  {"kind": "event", "event": {"type": "...", "origin": "...", "payload": {...}}}
  {"kind": "service", "service": "...", "available": true}
  {"kind": "command-result", "request": "...", "command": "...", "ok": true}
  {"kind": "privacy", "locked": false, "do_not_disturb": false}

O conteúdo das notificações não é gravado em log.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

ISLAND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = ISLAND_DIR.parents[1]
MEDIA_DIR = REPO_ROOT / "modules" / "media" / "python"
sys.path.insert(0, str(REPO_ROOT / "core"))
sys.path.insert(0, str(REPO_ROOT / "shared" / "libraries"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from player_selection import PREFIX, select_player, short_name  # noqa: E402
import system_actions  # noqa: E402
from system_state import SystemState, watch_system_bus  # noqa: E402

import ctypes  # noqa: E402
import signal  # noqa: E402


def _die_with_parent() -> None:
    """Encerra o processo filho quando o adaptador termina, inclusive por os._exit."""
    try:
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)
    except Exception:
        pass

RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
API_SOCKET = Path(os.environ.get("RICE_API_SOCKET") or (RUNTIME / "rice" / "rice.sock"))
PLAYER_PATH = "/org/mpris/MediaPlayer2"
PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
ICON_DIRS = [
    Path.home() / ".local/share/icons",
    Path("/usr/share/icons/hicolor"),
    Path("/usr/share/icons/Adwaita"),
    Path("/usr/share/pixmaps"),
]
NOTIFICATION_ICON_CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "rice" / "island" / "notification-icons"


def load_module(name: str):
    module_name = f"rice_island_media_{name}"
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, MEDIA_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class Output:
    def __init__(self) -> None:
        self.lock = threading.Lock()

    def send(self, message: dict[str, Any]) -> None:
        line = json.dumps(message, ensure_ascii=False, default=str)
        with self.lock:
            try:
                sys.stdout.write(line + "\n")
                sys.stdout.flush()
            except (BrokenPipeError, ValueError):
                os._exit(0)


OUT = Output()


def event(event_type: str, origin: str, payload: dict[str, Any], **extra: Any) -> None:
    body = {
        "id": uuid.uuid4().hex,
        "type": event_type,
        "origin": origin,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + f".{int(time.time() * 1000) % 1000:03d}+00:00",
        "payload": payload,
    }
    body.update(extra)
    OUT.send({"kind": "event", "event": body})


def service(name: str, available: bool, detail: str = "") -> None:
    OUT.send({"kind": "service", "service": name, "available": available, "detail": detail})
    event("system.service.available" if available else "system.service.unavailable", name, {"service": name, "detail": detail})


class CoreClient:
    """Cliente JSON-RPC mínimo para o socket da API local."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.available: bool | None = None
        self.failures = 0
        self.next_attempt = 0.0
        self.lock = threading.Lock()

    def call(self, method: str, params: dict[str, Any] | None = None, timeout: float = 15.0) -> dict[str, Any] | None:
        if time.monotonic() < self.next_attempt:
            return None
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(timeout)
                client.connect(str(self.path))
                request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
                client.sendall((json.dumps(request) + "\n").encode())
                buffer = b""
                while b"\n" not in buffer:
                    chunk = client.recv(65536)
                    if not chunk:
                        break
                    buffer += chunk
                    if len(buffer) > 1_048_576:
                        break
            response = json.loads(buffer.split(b"\n", 1)[0] or b"{}")
        except (OSError, ValueError):
            self._failed()
            return None
        self._succeeded()
        if "error" in response:
            return {"ok": False, "error": response["error"]}
        return response.get("result")

    def _failed(self) -> None:
        with self.lock:
            self.failures += 1
            delay = min(15.0, 0.5 * (2 ** min(self.failures, 5)))
            self.next_attempt = time.monotonic() + delay
            was = self.available
            self.available = False
        if was is not False:
            service("rice-core", False, "API local indisponível")

    def _succeeded(self) -> None:
        with self.lock:
            self.failures = 0
            self.next_attempt = 0.0
            was = self.available
            self.available = True
        if was is not True:
            service("rice-core", True)


CORE = CoreClient(API_SOCKET)


def media_settings() -> dict:
    try:
        import yaml

        data = yaml.safe_load((MEDIA_DIR.parent / "config" / "media.yaml").read_text(encoding="utf-8")) or {}
        local = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "rice" / "media.local.yaml"
        if local.is_file():
            override = yaml.safe_load(local.read_text(encoding="utf-8")) or {}
            for key, value in override.items():
                if isinstance(value, dict) and isinstance(data.get(key), dict):
                    data[key].update(value)
                else:
                    data[key] = value
        return data
    except Exception:
        return {}


SETTINGS = media_settings()


# --------------------------------------------------------------------------- mídia

class MediaAdapter:
    def __init__(self) -> None:
        self.mpris = load_module("mpris")
        self.artwork = load_module("artwork")
        self.manual: str | None = os.environ.get("RICE_ISLAND_PLAYER") or None
        self.current: str | None = None
        self.state: dict[str, Any] = {"available": False, "players": []}
        self.lock = threading.RLock()
        self.art_generation = 0
        self.art_key = ""
        self.art_cache: dict[str, dict] = {}
        self.lyrics_generation = 0
        self.lyrics_key = ""
        self.lyrics_cache: dict[str, dict] = {}
        self.lyrics_state: dict[str, Any] = {"state": "unavailable", "key": ""}
        self.pending_commands: dict[str, float] = {}
        self.refresh_pending = False

    def list_players(self) -> list[dict]:
        rows = []
        try:
            names = self.mpris.players()
        except Exception:
            return rows
        for name in names:
            try:
                info = self.mpris.now_playing(name)
                rows.append(info)
            except Exception:
                continue
        return rows

    def refresh(self, *, reason: str = "refresh", announce: bool = False) -> dict:
        with self.lock:
            players = self.list_players()
            preferred = (SETTINGS.get("player") or {}).get("preferred") or None
            chosen = select_player(players, manual=self.manual, preferred=preferred, current=self.current)
            previous = dict(self.state)
            previous_player = self.current
            self.current = chosen
            summary = [{"player": item["player"], "bus_name": item["bus_name"], "identity": item.get("identity"),
                        "status": item.get("status"), "track": item.get("track")} for item in players]
            if chosen is None:
                self.state = {"available": False, "players": summary, "status": "stopped"}
            else:
                info = next(item for item in players if item["bus_name"] == chosen)
                props = {}
                try:
                    props = self.mpris.properties(chosen)
                except Exception:
                    pass
                state = {key: value for key, value in info.items() if key != "art_url"}
                state.update({
                    "available": True,
                    "players": summary,
                    "art_url": info.get("art_url"),
                    "rate": props.get("Rate", 1.0),
                    "can_play": props.get("CanPlay", True),
                    "can_pause": props.get("CanPause", True),
                    "position_at": int(time.time() * 1000),
                    "manual_player": self.manual,
                })
                art = self.art_cache.get(self._art_identity(state))
                state["artwork"] = art or {"available": False, "local_path": None, "loading": bool(info.get("art_url"))}
                self.state = state
            snapshot = dict(self.state)
        OUT.send({"kind": "media", "state": self.public_state(snapshot), "reason": reason})
        self._schedule_artwork(snapshot)
        self._schedule_lyrics(snapshot)
        if announce:
            self._announce(previous, snapshot, previous_player)
        return snapshot

    @staticmethod
    def public_state(state: dict) -> dict:
        body = dict(state)
        body.pop("art_url", None)
        return body

    def _announce(self, previous: dict, current: dict, previous_player: str | None) -> None:
        if not current.get("available"):
            if previous.get("available"):
                event("media.player.disappeared", "mpris", {"player": previous.get("player")})
            return
        payload = {
            "player": current.get("player"),
            "title": current.get("track") or "",
            "artist": current.get("artist") or "",
            "album": current.get("album") or "",
            "playing": current.get("status") == "playing",
            "status": current.get("status"),
            "track_id": current.get("track_id"),
        }
        track_changed = (previous.get("track_id"), previous.get("track"), previous.get("artist"), previous.get("bus_name")) != (
            current.get("track_id"), current.get("track"), current.get("artist"), current.get("bus_name"))
        del previous_player
        if not previous.get("available") or track_changed:
            if current.get("track") or current.get("track_id"):
                event("media.track.changed", "mpris", payload)
            return
        if previous.get("status") != current.get("status"):
            if current.get("status") == "stopped":
                event("media.playback.changed", "mpris", payload, present=False)
            else:
                event("media.playback.changed", "mpris", payload)
            return
        fields = ("album", "duration_ms", "can_seek", "can_go_next", "can_go_previous")
        if any(previous.get(field) != current.get(field) for field in fields):
            event("media.metadata.updated", "mpris", payload)

    def schedule_refresh(self, reason: str, announce: bool = True, delay: float = 0.05) -> None:
        with self.lock:
            if self.refresh_pending:
                return
            self.refresh_pending = True

        def run() -> None:
            time.sleep(delay)
            with self.lock:
                self.refresh_pending = False
            try:
                self.refresh(reason=reason, announce=announce)
            except Exception as exc:
                OUT.send({"kind": "adapter-error", "adapter": "media", "error": type(exc).__name__})

        threading.Thread(target=run, name="island-media-refresh", daemon=True).start()

    @staticmethod
    def _art_identity(state: dict) -> str:
        return hashlib.sha256(f"{state.get('player')}|{state.get('art_url') or ''}".encode()).hexdigest()

    def _schedule_artwork(self, state: dict) -> None:
        if not state.get("available"):
            return
        identity = self._art_identity(state)
        key = f"{state.get('player')}|{state.get('track_id')}|{state.get('track')}"
        with self.lock:
            if identity == self.art_key and identity in self.art_cache:
                return
            self.art_generation += 1
            generation = self.art_generation
            self.art_key = identity
            cached = self.art_cache.get(identity)
        if cached is not None:
            OUT.send({"kind": "artwork", "key": key, **cached})
            return
        url = state.get("art_url")
        if not url:
            result = {"available": False, "local_path": None, "reason": "o player não informou capa"}
            self.art_cache[identity] = result
            OUT.send({"kind": "artwork", "key": key, **result})
            return

        def run() -> None:
            cfg = SETTINGS.get("artwork") or {}
            try:
                result = self.artwork.fetch(url, max_bytes=int(cfg.get("max_bytes", 5_242_880)),
                                            timeout=float(cfg.get("download_timeout_seconds", 10)))
                self.artwork.enforce_limit(int(cfg.get("cache_limit_bytes", 104_857_600)))
            except Exception as exc:
                result = {"available": False, "local_path": None, "reason": f"falha ao obter a capa: {type(exc).__name__}"}
            result = {k: v for k, v in result.items() if k != "source"}
            if result.get("available") and result.get("local_path") and not Path(result["local_path"]).is_file():
                result = {"available": False, "local_path": None, "reason": "arquivo de capa ausente"}
            with self.lock:
                self.art_cache[identity] = result
                if len(self.art_cache) > 32:
                    self.art_cache.pop(next(iter(self.art_cache)))
                stale = generation != self.art_generation
                if not stale and self.state.get("available"):
                    self.state["artwork"] = result
            if stale:
                OUT.send({"kind": "artwork-discarded", "key": key})
                return
            OUT.send({"kind": "artwork", "key": key, **result})

        threading.Thread(target=run, name="island-artwork", daemon=True).start()

    @staticmethod
    def lyrics_identity(state: dict) -> str:
        duration = round(state["duration_ms"] / 1000) if state.get("duration_ms") else None
        raw = json.dumps([state.get("track"), state.get("artist"), state.get("album"), duration], ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _schedule_lyrics(self, state: dict, force: bool = False) -> None:
        if not state.get("available") or not state.get("track"):
            with self.lock:
                self.lyrics_state = {"state": "unavailable", "key": "", "reason": "nenhuma faixa"}
            OUT.send({"kind": "lyrics", **self.lyrics_state})
            return
        identity = self.lyrics_identity(state)
        with self.lock:
            if identity == self.lyrics_key and not force:
                return
            self.lyrics_generation += 1
            generation = self.lyrics_generation
            self.lyrics_key = identity
            cached = self.lyrics_cache.get(identity)
        if cached is not None and not force:
            self._publish_lyrics(cached, identity, generation)
            return
        with self.lock:
            self.lyrics_state = {"state": "loading", "key": identity, "provider": "lrclib"}
        OUT.send({"kind": "lyrics", **self.lyrics_state})

        def run() -> None:
            result = self.lookup_lyrics(state)
            with self.lock:
                if result.get("state") not in {"error", "unavailable"} or result.get("cacheable"):
                    self.lyrics_cache[identity] = result
                    if len(self.lyrics_cache) > 32:
                        self.lyrics_cache.pop(next(iter(self.lyrics_cache)))
            self._publish_lyrics(result, identity, generation)

        threading.Thread(target=run, name="island-lyrics", daemon=True).start()

    def _publish_lyrics(self, result: dict, identity: str, generation: int) -> None:
        with self.lock:
            if generation != self.lyrics_generation:
                OUT.send({"kind": "lyrics-discarded", "key": identity})
                return
            self.lyrics_state = {**result, "key": identity}
            body = dict(self.lyrics_state)
        OUT.send({"kind": "lyrics", **body})

    def lookup_lyrics(self, state: dict) -> dict:
        return lyrics_lookup(state)

    def command(self, name: str, request: str, argument: Any = None) -> None:
        with self.lock:
            player = self.current
            state = dict(self.state)
        if os.environ.get("RICE_ISLAND_SIMULATION") == "1":
            OUT.send({"kind": "command-result", "request": request, "command": name, "ok": False, "simulated": True,
                      "message": "Modo de simulação: o comando não foi enviado ao player."})
            return
        if not player or not state.get("available"):
            OUT.send({"kind": "command-result", "request": request, "command": name, "ok": False,
                      "message": "Nenhum player disponível."})
            return
        capability = {
            "next": state.get("can_go_next"),
            "previous": state.get("can_go_previous"),
            "seek": state.get("can_seek"),
            "play": state.get("can_play", True),
            "pause": state.get("can_pause", True),
        }
        if state.get("can_control") is False or capability.get(name) is False:
            OUT.send({"kind": "command-result", "request": request, "command": name, "ok": False,
                      "message": "O player não oferece esta ação."})
            return
        methods = {"play": "Play", "pause": "Pause", "play-pause": "PlayPause", "next": "Next", "previous": "Previous"}
        try:
            if name in methods:
                self.mpris.call(player, methods[name])
            elif name == "seek":
                import dbus

                position_ms = max(0, int(float(argument)))
                if state.get("duration_ms"):
                    position_ms = min(position_ms, int(state["duration_ms"]))
                if not state.get("track_id"):
                    raise RuntimeError("faixa sem identificador")
                self.mpris.call(player, "SetPosition", dbus.ObjectPath(state["track_id"]), dbus.Int64(position_ms * 1000))
                event("media.position.updated", "mpris", {"position_ms": position_ms, "seek": True})
            else:
                raise RuntimeError("comando desconhecido")
            ok, message = True, ""
        except Exception as exc:
            ok, message = False, f"O comando não foi concluído: {type(exc).__name__}"
        OUT.send({"kind": "command-result", "request": request, "command": name, "ok": ok, "message": message})
        self.schedule_refresh(reason=f"command:{name}", announce=True, delay=0.15)

    def seeked(self, position_us: int) -> None:
        position_ms = int(position_us) // 1000
        with self.lock:
            if self.state.get("available"):
                self.state["position_ms"] = position_ms
                self.state["position_at"] = int(time.time() * 1000)
                snapshot = self.public_state(self.state)
            else:
                snapshot = None
        event("media.position.updated", "mpris", {"position_ms": position_ms, "seek": True})
        if snapshot:
            OUT.send({"kind": "media", "state": snapshot, "reason": "seeked"})


def lyrics_lookup(state: dict) -> dict:
    cfg = SETTINGS.get("lyrics") or {}
    provider = cfg.get("provider", "lrclib")
    if not cfg.get("enabled", True):
        return {"state": "unavailable", "provider": provider, "reason": "consulta de letras desativada"}
    title = state.get("track")
    artist = state.get("artist")
    if not title or not artist:
        return {"state": "not_found", "provider": provider, "reason": "título ou artista indisponível"}
    duration = round(state["duration_ms"] / 1000) if state.get("duration_ms") else None
    params: dict[str, Any] = {"title": title, "artist": artist, "sync": True}
    if state.get("album"):
        params["album"] = state["album"]
    if duration:
        params["duration"] = duration
    timeout = float(cfg.get("timeout_seconds", 10)) + 5
    response = CORE.call("media.lyrics", params, timeout=timeout)
    if response is None:
        # A API local não respondeu. O provider do módulo media continua disponível.
        try:
            lyrics = load_module("lyrics")
            data = lyrics.lookup(title, artist, state.get("album"), duration, cfg)
            data["synced_lines"] = lyrics.parse_lrc(data.get("synced"))
            response = {"ok": bool(data.get("found")), "data": data, "exit_code": 0 if data.get("found") else 3,
                        "message": data.get("reason")}
        except Exception as exc:
            return {"state": "error", "provider": provider, "reason": type(exc).__name__}
    if response.get("error"):
        return {"state": "error", "provider": provider, "reason": "resposta inválida da API local"}
    data = response.get("data")
    if not isinstance(data, dict):
        return {"state": "error", "provider": provider, "reason": "resposta inválida"}
    return classify_lyrics(data, response, provider)


def classify_lyrics(data: dict, response: dict, provider: str) -> dict:
    if data.get("error"):
        text = str(data.get("error"))
        state = "unavailable" if "indisponível" in text or "timed out" in text else "error"
        return {"state": state, "provider": data.get("provider", provider), "reason": text}
    if not data.get("found"):
        return {"state": "not_found", "provider": data.get("provider", provider), "reason": data.get("reason") or response.get("message") or "nenhuma letra encontrada"}
    if data.get("instrumental"):
        return {"state": "static", "provider": data.get("provider", provider), "instrumental": True, "lines": [], "plain": ""}
    synced = data.get("synced_lines")
    if not synced and data.get("synced"):
        lyrics = load_module("lyrics")
        synced = lyrics.parse_lrc(data.get("synced"))
    if synced:
        lines = [{"time_ms": int(item.get("time_ms", 0)), "text": str(item.get("text", ""))} for item in synced if isinstance(item, dict)]
        return {"state": "synchronized", "provider": data.get("provider", provider), "lines": lines,
                "cached": bool(data.get("cached")), "id": data.get("id")}
    plain = data.get("plain")
    if isinstance(plain, str) and plain.strip():
        return {"state": "static", "provider": data.get("provider", provider), "plain": plain,
                "lines": [{"text": line} for line in plain.splitlines()], "cached": bool(data.get("cached")), "id": data.get("id")}
    return {"state": "available", "provider": data.get("provider", provider), "lines": []}


# --------------------------------------------------------------------------- áudio

class AudioAdapter:
    def __init__(self) -> None:
        self.previous: dict[str, Any] | None = None
        self.lock = threading.Lock()
        self.process: subprocess.Popen | None = None
        self.pending = False

    def read(self) -> dict | None:
        response = CORE.call("audio.status", timeout=5)
        if response and response.get("ok") and isinstance(response.get("data"), dict):
            data = response["data"]
            sinks = data.get("sinks") or []
            default = next((sink for sink in sinks if sink.get("default")), sinks[0] if sinks else None)
            if default is None:
                return {"available": False}
            return {
                "available": True,
                "sink": default.get("name"),
                "sink_id": default.get("id"),
                "default_sink": data.get("default_sink"),
                "volume": round(float(default.get("volume", 0)) * 100),
                "muted": bool(default.get("muted")),
            }
        return None

    def refresh(self, announce: bool) -> None:
        current = self.read()
        with self.lock:
            previous = self.previous
            if current is not None:
                self.previous = current
        if current is None:
            if previous is None or previous.get("available", True):
                service("audio", False, "estado do áudio indisponível")
                with self.lock:
                    self.previous = {"available": False}
            return
        OUT.send({"kind": "audio", "state": current})
        if previous is not None and previous.get("available") is False:
            service("audio", True)
        if not announce or previous is None or not previous.get("available", True):
            return
        payload = {"volume": current["volume"], "muted": current["muted"], "device": current["sink"], "label": "Volume"}
        if previous.get("muted") != current["muted"]:
            event("audio.mute.changed", "pipewire", payload)
        elif previous.get("volume") != current["volume"] or previous.get("default_sink") != current.get("default_sink"):
            event("audio.volume.changed", "pipewire", payload)

    def schedule(self) -> None:
        with self.lock:
            if self.pending:
                return
            self.pending = True

        def run() -> None:
            time.sleep(0.03)
            with self.lock:
                self.pending = False
            self.refresh(announce=True)

        threading.Thread(target=run, name="island-audio", daemon=True).start()

    def subscribe(self) -> None:
        delay = 1.0
        while True:
            try:
                self.process = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                                preexec_fn=_die_with_parent)
            except OSError:
                service("audio", False, "pactl indisponível")
                time.sleep(min(30, delay))
                delay *= 2
                continue
            assert self.process.stdout is not None
            for line in self.process.stdout:
                delay = 1.0
                if " on sink " in line or " on server " in line or " on source " in line:
                    self.schedule()
            self.process.wait()
            service("audio", False, "assinatura de eventos do áudio encerrada")
            time.sleep(min(30, delay))
            delay = min(30, delay * 2)


# --------------------------------------------------------------------------- notificações

TAG = re.compile(r"<[^>]*>")


def clean(value: Any, limit: int = 240) -> str:
    if value is None or isinstance(value, (dict, list, tuple)):
        return ""
    text = TAG.sub("", str(value))
    for source, target in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", "\""), ("&#39;", "'"), ("&amp;", "&")):
        text = text.replace(source, target)
    text = "".join(ch for ch in text if ch >= " " or ch in "\n\t")
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def resolve_icon(app_icon: str, hints: dict) -> str | None:
    candidates = []
    image_path = hints.get("image-path") or hints.get("image_path")
    if isinstance(image_path, str) and image_path:
        candidates.append(image_path)
    if app_icon:
        candidates.append(app_icon)
    for candidate in candidates:
        if candidate.startswith("file://"):
            candidate = candidate[7:]
        path = Path(candidate)
        if path.is_absolute() and path.is_file():
            return str(path)
        if "/" in candidate:
            continue
        for directory in ICON_DIRS:
            if not directory.is_dir():
                continue
            for pattern in (f"{candidate}.png", f"{candidate}.svg", f"*/apps/{candidate}.png", f"*/apps/{candidate}.svg",
                            f"*/*/apps/{candidate}.png", f"*/*/apps/{candidate}.svg"):
                found = next(iter(sorted(directory.glob(pattern))), None)
                if found:
                    return str(found)
    data = hints.get("image-data") or hints.get("image_data") or hints.get("icon_data")
    if isinstance(data, (list, tuple)) and len(data) >= 7:
        try:
            from PIL import Image

            width, height, stride, alpha, bits, channels = (int(data[i]) for i in range(6))
            raw = bytes(data[6])
            if width <= 0 or height <= 0 or width > 1024 or height > 1024 or bits != 8 or len(raw) > 8 * 1024 * 1024:
                return None
            mode = "RGBA" if alpha else "RGB"
            image = Image.frombytes(mode, (width, height), raw, "raw", mode, stride)
            NOTIFICATION_ICON_CACHE.mkdir(parents=True, exist_ok=True)
            target = NOTIFICATION_ICON_CACHE / (hashlib.sha256(raw).hexdigest() + ".png")
            if not target.exists():
                image.save(target)
            files = sorted(NOTIFICATION_ICON_CACHE.glob("*.png"), key=lambda item: item.stat().st_mtime)
            for old in files[:-32]:
                old.unlink(missing_ok=True)
            return str(target)
        except Exception:
            return None
    return None


class NotificationAdapter:
    def __init__(self) -> None:
        self.calls: dict[tuple[str, int], dict] = {}
        self.locked = False
        self.dnd = False
        self.dnd_checked = 0.0
        self.lock = threading.Lock()
        self.owner: str | None = None

    def privacy(self) -> None:
        OUT.send({"kind": "privacy", "locked": self.locked, "do_not_disturb": self.dnd})

    def refresh_dnd(self) -> None:
        if time.monotonic() - self.dnd_checked < 2:
            return
        self.dnd_checked = time.monotonic()
        response = CORE.call("notifications.status", timeout=5)
        if response and isinstance(response.get("data"), dict):
            dnd = bool(response["data"].get("do_not_disturb"))
            if dnd != self.dnd:
                self.dnd = dnd
                self.privacy()

    def on_notify(self, sender: str, serial: int, args: list) -> None:
        try:
            app_name = clean(args[0], 80) if len(args) > 0 else ""
            replaces_id = int(args[1]) if len(args) > 1 else 0
            app_icon = str(args[2]) if len(args) > 2 else ""
            summary = clean(args[3], 160) if len(args) > 3 else ""
            body = clean(args[4], 240) if len(args) > 4 else ""
            hints = dict(args[6]) if len(args) > 6 and hasattr(args[6], "keys") else {}
            timeout = int(args[7]) if len(args) > 7 else -1
        except Exception:
            return
        urgency = hints.get("urgency")
        try:
            urgency = int(urgency) if urgency is not None else 1
        except (TypeError, ValueError):
            urgency = 1
        plain_hints = {key: hints[key] for key in ("image-path", "image_path") if key in hints and isinstance(hints[key], str)}
        for key in ("image-data", "image_data", "icon_data"):
            if key in hints:
                plain_hints[key] = hints[key]
        record = {
            "app_name": app_name,
            "replaces_id": replaces_id,
            "summary": summary,
            "body": body,
            "urgency": urgency,
            "timeout": timeout if timeout > 0 else None,
            "icon": None,
            "icon_source": (app_icon, plain_hints),
            "transient": bool(hints.get("transient", False)),
        }
        with self.lock:
            self.calls[(sender, serial)] = record
            if len(self.calls) > 64:
                self.calls.pop(next(iter(self.calls)))

    def on_reply(self, destination: str, reply_serial: int, args: list) -> None:
        with self.lock:
            record = self.calls.pop((destination, reply_serial), None)
        if record is None:
            return
        notification_id = int(args[0]) if args else None
        self.refresh_dnd()
        icon_name, hints = record.pop("icon_source")
        try:
            record["icon"] = resolve_icon(icon_name, hints)
        except Exception:
            record["icon"] = None
        suppressed = self.locked or self.dnd
        payload = {
            "notificationId": notification_id,
            "source": record["app_name"] or "Notificação",
            "app_name": record["app_name"],
            "title": record["summary"] or record["app_name"] or "Notificação",
            "body": record["body"],
            "urgency": record["urgency"],
            "icon": record["icon"],
            "timeout": record["timeout"],
            "replaces": record["replaces_id"] != 0,
        }
        if suppressed:
            payload = {"notificationId": notification_id, "urgency": record["urgency"], "suppressed": True,
                       "title": "Notificação", "source": "", "body": ""}
        kind = "notification.updated" if record["replaces_id"] else "notification.received"
        event(kind, "notifications", payload, suppressed=suppressed)

    def on_closed(self, args: list) -> None:
        if not args:
            return
        event("notification.closed", "notifications", {"notificationId": int(args[0]), "reason": int(args[1]) if len(args) > 1 else None})


MEDIA: MediaAdapter | None = None
AUDIO = AudioAdapter()
NOTIFICATIONS = NotificationAdapter()
SYSTEM: SystemState | None = None


def dbus_loop() -> None:
    delay = 1.0
    while True:
        try:
            import dbus
            from dbus.mainloop.glib import DBusGMainLoop
            from gi.repository import GLib

            DBusGMainLoop(set_as_default=True)
            session = dbus.SessionBus()
        except Exception as exc:
            service("dbus", False, type(exc).__name__)
            time.sleep(min(30, delay))
            delay = min(30, delay * 2)
            continue

        owners: dict[str, str] = {}

        def refresh_owners() -> None:
            owners.clear()
            try:
                for name in session.list_names():
                    name = str(name)
                    if name.startswith(PREFIX) and name != PREFIX + "playerctld":
                        owners[str(session.get_name_owner(name))] = name
            except Exception:
                pass

        refresh_owners()

        def on_owner(name, old, new) -> None:
            name = str(name)
            if name == "org.freedesktop.Notifications":
                service("notifications", bool(str(new)), "servidor de notificações")
                return
            if not name.startswith(PREFIX) or name.endswith(".playerctld"):
                return
            refresh_owners()
            if str(new) and not str(old):
                event("media.player.appeared", "mpris", {"player": short_name(name)})
            elif str(old) and not str(new):
                event("media.player.disappeared", "mpris", {"player": short_name(name)})
            if MEDIA:
                MEDIA.schedule_refresh("player-owner", announce=True, delay=0.2)

        def on_properties(interface, changed, invalidated, sender=None, path=None) -> None:
            if str(interface) != PLAYER_IFACE or MEDIA is None:
                return
            if sender is not None and str(sender) not in owners:
                refresh_owners()
            MEDIA.schedule_refresh("properties", announce=True)

        def on_seeked(position, sender=None) -> None:
            if MEDIA is None:
                return
            name = owners.get(str(sender))
            if name is None or name == MEDIA.current:
                MEDIA.seeked(int(position))

        session.add_signal_receiver(on_owner, signal_name="NameOwnerChanged", dbus_interface="org.freedesktop.DBus")
        session.add_signal_receiver(on_properties, signal_name="PropertiesChanged",
                                    dbus_interface="org.freedesktop.DBus.Properties", sender_keyword="sender", path_keyword="path")
        session.add_signal_receiver(on_seeked, signal_name="Seeked", dbus_interface=PLAYER_IFACE, sender_keyword="sender")

        def on_screensaver(active) -> None:
            NOTIFICATIONS.locked = bool(active)
            NOTIFICATIONS.privacy()
            event("session.locked" if active else "session.unlocked", "session", {"active": bool(active)})

        session.add_signal_receiver(on_screensaver, signal_name="ActiveChanged", dbus_interface="org.freedesktop.ScreenSaver")

        def on_message(connection, message):
            try:
                if isinstance(message, dbus.lowlevel.MethodCallMessage):
                    if message.get_interface() == "org.freedesktop.Notifications" and message.get_member() == "Notify":
                        NOTIFICATIONS.on_notify(str(message.get_sender()), int(message.get_serial()), list(message.get_args_list()))
                elif isinstance(message, dbus.lowlevel.MethodReturnMessage):
                    NOTIFICATIONS.on_reply(str(message.get_destination()), int(message.get_reply_serial()), list(message.get_args_list()))
                elif isinstance(message, dbus.lowlevel.SignalMessage):
                    if message.get_interface() == "org.freedesktop.Notifications" and message.get_member() == "NotificationClosed":
                        NOTIFICATIONS.on_closed(list(message.get_args_list()))
            except Exception:
                pass
            return

        try:
            session.add_match_string("eavesdrop='true',type='method_call',interface='org.freedesktop.Notifications',member='Notify'")
            session.add_match_string("eavesdrop='true',type='method_return'")
            session.add_match_string("type='signal',interface='org.freedesktop.Notifications',member='NotificationClosed'")
            session.add_message_filter(on_message)
            notifications_observed = True
        except Exception as exc:
            notifications_observed = False
            service("notifications", False, f"monitoramento indisponível: {type(exc).__name__}")

        try:
            NOTIFICATIONS.owner = str(session.get_name_owner("org.freedesktop.Notifications"))
            service("notifications", notifications_observed, "mako permanece o servidor de notificações")
        except Exception:
            service("notifications", False, "nenhum servidor de notificações registrado")

        service("dbus", True)
        if MEDIA:
            MEDIA.schedule_refresh("startup", announce=False, delay=0)
        loop = GLib.MainLoop()
        try:
            loop.run()
        except Exception:
            pass
        service("dbus", False, "loop D-Bus encerrado")
        time.sleep(min(30, delay))
        delay = min(30, delay * 2)


def core_subscription() -> None:
    """Acompanha eventos publicados pelo daemon, como bloqueio de sessão."""
    delay = 1.0
    while True:
        try:
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.connect(str(API_SOCKET))
            request = {"jsonrpc": "2.0", "id": 1, "method": "events.subscribe", "params": {"prefixes": ["session."]}}
            client.sendall((json.dumps(request) + "\n").encode())
            stream = client.makefile("r", encoding="utf-8")
            delay = 1.0
            for line in stream:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if message.get("method") != "events.event":
                    continue
                params = message.get("params") or {}
                if params.get("replay"):
                    continue
                item = params.get("event") or {}
                name = item.get("name")
                if name in {"session.locked", "session.unlocked"}:
                    locked = name == "session.locked"
                    if locked != NOTIFICATIONS.locked:
                        NOTIFICATIONS.locked = locked
                        NOTIFICATIONS.privacy()
                        event(name, "rice-core", {"active": locked})
        except OSError:
            pass
        time.sleep(min(30, delay))
        delay = min(30, delay * 2)


def handle_command(message: dict) -> None:
    command = str(message.get("command") or "")
    request = str(message.get("request") or "")
    if command == "system-refresh":
        if SYSTEM is not None:
            sections = message.get("sections")
            SYSTEM.request(sections if isinstance(sections, list) else None)
        return
    if command == "system-view":
        if SYSTEM is not None:
            SYSTEM.set_view(message.get("expanded") is True)
        return
    if command == "system-privacy":
        if SYSTEM is not None:
            SYSTEM.set_private(message.get("private") is True)
        return
    if command == "system-action":
        if SYSTEM is None:
            OUT.send({"kind": "command-result", "request": request, "command": str(message.get("action") or ""), "ok": False,
                      "message": "Integração com o sistema indisponível."})
            return
        threading.Thread(target=SYSTEM.action, args=(message,), name="island-system-action", daemon=True).start()
        return
    if os.environ.get("RICE_ISLAND_SIMULATION") == "1" and command in {"play", "pause", "play-pause", "next", "previous", "seek"}:
        OUT.send({"kind": "command-result", "request": request, "command": command, "ok": False, "simulated": True,
                  "message": "Modo de simulação: o comando não foi enviado ao player."})
        return
    if MEDIA is None:
        OUT.send({"kind": "command-result", "request": request, "command": command, "ok": False,
                  "message": "Integração de mídia indisponível."})
        return
    if command in {"play", "pause", "play-pause", "next", "previous", "seek"}:
        MEDIA.command(command, request, message.get("position_ms"))
    elif command == "refresh":
        MEDIA.schedule_refresh("requested", announce=False, delay=0)
        threading.Thread(target=lambda: AUDIO.refresh(announce=False), daemon=True).start()
    elif command == "lyrics":
        with MEDIA.lock:
            state = dict(MEDIA.state)
        MEDIA._schedule_lyrics(state, force=bool(message.get("force")))
    elif command == "select-player":
        MEDIA.manual = message.get("player") or None
        MEDIA.schedule_refresh("select-player", announce=False, delay=0)
    elif command == "show-media":
        with MEDIA.lock:
            state = dict(MEDIA.state)
        if state.get("available"):
            event("media.track.changed", "user", {
                "player": state.get("player"),
                "title": state.get("track") or "",
                "artist": state.get("artist") or "",
                "playing": state.get("status") == "playing",
                "status": state.get("status"),
                "requested": True,
            })


def stdin_loop() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if isinstance(message, dict):
            try:
                handle_command(message)
            except Exception as exc:
                OUT.send({"kind": "command-result", "request": message.get("request"), "command": message.get("command"),
                          "ok": False, "message": type(exc).__name__})
    os._exit(0)


def main() -> int:
    global MEDIA
    if os.environ.get("RICE_ISLAND_SIMULATION") == "1":
        OUT.send({"kind": "service", "service": "simulation", "available": True, "detail": "integrações reais desativadas"})
        stdin_loop()
        return 0
    try:
        MEDIA = MediaAdapter()
    except Exception as exc:
        service("media", False, type(exc).__name__)
    global SYSTEM
    SYSTEM = SystemState(CORE.call, OUT.send, event, simulation=False)
    threading.Thread(target=watch_system_bus, args=(SYSTEM, service), name="island-system-bus", daemon=True).start()
    SYSTEM.request()
    threading.Thread(target=dbus_loop, name="island-dbus", daemon=True).start()
    threading.Thread(target=AUDIO.subscribe, name="island-audio-subscribe", daemon=True).start()
    threading.Thread(target=core_subscription, name="island-core-events", daemon=True).start()
    threading.Thread(target=lambda: AUDIO.refresh(announce=False), daemon=True).start()
    NOTIFICATIONS.refresh_dnd()
    NOTIFICATIONS.privacy()
    stdin_loop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
