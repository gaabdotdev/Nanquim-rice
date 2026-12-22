"""Comandos do Media Center."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(ROOT / "core"))

import yaml  # noqa: E402

from rice_core import paths  # noqa: E402
from rice_module import (  # noqa: E402
    EXIT_CONFIRMATION,
    EXIT_ERROR,
    EXIT_OK,
    EXIT_UNAVAILABLE,
    EXIT_USAGE,
    Result,
    command_exists,
    confirm,
    doctor_item,
)


def _load(name: str):
    module_name = f"rice_media_{name}"
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mpris = _load("mpris")
artwork = _load("artwork")
lyrics = _load("lyrics")
spotify = _load("spotify")

MODULE = "media"
DEFAULT_CONFIG = HERE.parent / "config" / "media.yaml"


def settings() -> dict:
    data = yaml.safe_load(DEFAULT_CONFIG.read_text(encoding="utf-8")) or {}
    user = paths.config_home() / "rice" / "media.local.yaml"
    if user.is_file():
        override = yaml.safe_load(user.read_text(encoding="utf-8")) or {}
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(data.get(key), dict):
                data[key].update(value)
            else:
                data[key] = value
    return data


def register(sub) -> None:
    media = sub.add_parser("media", help="controle de mídia, reprodução atual, capas e letras")
    media.add_argument("--player", help="player MPRIS específico")
    actions = media.add_subparsers(dest="action")
    actions.add_parser("status", help="faixa em reprodução")
    actions.add_parser("players", help="players MPRIS disponíveis")
    for name in ("play", "pause", "play-pause", "next", "previous", "stop"):
        actions.add_parser(name)
    volume = actions.add_parser("volume")
    volume.add_argument("value", nargs="?", help="valor entre 0 e 1, ou ajuste +0.05 / -0.05")
    seek = actions.add_parser("seek")
    seek.add_argument("offset", help="deslocamento em segundos, por exemplo 10 ou -10; use @ para posição absoluta")
    art = actions.add_parser("artwork", help="capa da faixa atual")
    art.add_argument("--clear-cache", action="store_true")
    art.add_argument("--cache-status", action="store_true")
    lyr = actions.add_parser("lyrics", help="letra da faixa atual pelo LRCLIB")
    lyr.add_argument("--sync", action="store_true", help="mostra a letra sincronizada")
    lyr.add_argument("--title")
    lyr.add_argument("--artist")
    lyr.add_argument("--album")
    lyr.add_argument("--duration", type=int, help="duração em segundos")
    lyr.add_argument("--clear-cache", action="store_true")

    sp = actions.add_parser("spotify", help="integração opcional com a Spotify Web API")
    sp_actions = sp.add_subparsers(dest="spotify_action")
    sp_actions.add_parser("status")
    login = sp_actions.add_parser("login")
    login.add_argument("--with-control", action="store_true", help="solicita também user-modify-playback-state")
    login.add_argument("--no-browser", action="store_true")
    sp_actions.add_parser("logout")
    sp_actions.add_parser("current")
    sp_actions.add_parser("devices")
    control = sp_actions.add_parser("control")
    control.add_argument("operation", choices=["play", "pause", "next", "previous"])


def selected_player(args) -> str | None:
    preferred = getattr(args, "player", None) or (settings().get("player") or {}).get("preferred") or None
    return mpris.choose(preferred)


def status_payload(bus_name: str, *, with_art: bool) -> dict:
    data = mpris.now_playing(bus_name)
    art_url = data.pop("art_url", None)
    if with_art and (settings().get("artwork") or {}).get("enabled", True):
        cfg = settings().get("artwork") or {}
        data["artwork"] = artwork.fetch(art_url, max_bytes=int(cfg.get("max_bytes", 5_242_880)),
                                        timeout=float(cfg.get("download_timeout_seconds", 10)))
        artwork.enforce_limit(int(cfg.get("cache_limit_bytes", 104_857_600)))
        data["artwork"].pop("source", None)
    else:
        data["artwork"] = {"available": bool(art_url), "local_path": None}
    return data


def handle(args, ctx) -> Result:
    action = args.action or "status"
    if action == "spotify":
        return spotify_command(args, ctx)
    if action == "artwork" and (args.clear_cache or args.cache_status):
        if args.cache_status:
            return Result(EXIT_OK, artwork.usage())
        if not confirm("Limpar o cache de capas?", assume_yes=ctx.yes):
            return Result(EXIT_CONFIRMATION, message="Limpeza cancelada; confirme com --yes.")
        return Result(EXIT_OK, artwork.clear())
    if action == "lyrics" and args.clear_cache:
        return Result(EXIT_OK, {"removed": lyrics.clear_cache()})

    try:
        if action == "players":
            rows = []
            for name in mpris.players():
                try:
                    info = mpris.now_playing(name)
                    rows.append({"player": info["player"], "identity": info["identity"], "status": info["status"], "track": info["track"]})
                except mpris.MprisError as exc:
                    rows.append({"player": mpris.short_name(name), "error": str(exc)})
            return Result(EXIT_OK, rows, f"{len(rows)} player(s) MPRIS.")

        if action == "lyrics" and args.title and args.artist:
            return lyrics_command(args, None, ctx)

        player = selected_player(args)
        if player is None:
            return Result(EXIT_UNAVAILABLE, {"players": [], "status": "stopped"}, "Nenhum player MPRIS está em execução.")

        if action == "status":
            return Result(EXIT_OK, status_payload(player, with_art=True))
        if action == "artwork":
            data = status_payload(player, with_art=True)
            return Result(EXIT_OK if data["artwork"].get("available") else EXIT_UNAVAILABLE,
                          {"player": data["player"], "track": data["track"], "artwork": data["artwork"]})
        if action == "lyrics":
            return lyrics_command(args, mpris.now_playing(player), ctx)

        methods = {"play": "Play", "pause": "Pause", "play-pause": "PlayPause", "next": "Next", "previous": "Previous", "stop": "Stop"}
        if action in methods:
            if ctx.dry_run:
                return Result(EXIT_OK, message=f"Dry-run: {methods[action]} em {mpris.short_name(player)}")
            mpris.call(player, methods[action])
            return Result(EXIT_OK, {"player": mpris.short_name(player), "action": action}, f"{action}: {mpris.short_name(player)}")
        if action == "volume":
            import dbus

            current = mpris.properties(player).get("Volume")
            if args.value is None:
                return Result(EXIT_OK, {"player": mpris.short_name(player), "volume": current})
            if not re.fullmatch(r"[+-]?(\d+(\.\d+)?|\.\d+)", args.value):
                return Result(EXIT_USAGE, message="Volume inválido.")
            value = float(args.value)
            if args.value.startswith(("+", "-")):
                value = float(current or 0) + value
            value = max(0.0, min(1.0, value))
            if ctx.dry_run:
                return Result(EXIT_OK, message=f"Dry-run: volume {value}")
            mpris.set_property(player, "Volume", dbus.Double(value))
            return Result(EXIT_OK, {"player": mpris.short_name(player), "volume": value})
        if action == "seek":
            info = mpris.now_playing(player)
            if not info.get("can_seek"):
                return Result(EXIT_UNAVAILABLE, message=f"{info['player']} não permite alterar a posição.")
            absolute = args.offset.startswith("@")
            raw = args.offset[1:] if absolute else args.offset
            if not re.fullmatch(r"[+-]?\d+(\.\d+)?", raw):
                return Result(EXIT_USAGE, message="Posição inválida.")
            microseconds = int(float(raw) * 1_000_000)
            if ctx.dry_run:
                return Result(EXIT_OK, message=f"Dry-run: seek {args.offset}")
            import dbus

            if absolute:
                if not info.get("track_id"):
                    return Result(EXIT_UNAVAILABLE, message="O player não informou o identificador da faixa.")
                mpris.call(player, "SetPosition", dbus.ObjectPath(info["track_id"]), dbus.Int64(max(0, microseconds)))
            else:
                mpris.call(player, "Seek", dbus.Int64(microseconds))
            return Result(EXIT_OK, {"player": info["player"], "offset": args.offset})
    except mpris.MprisError as exc:
        return Result(EXIT_UNAVAILABLE, message=str(exc))
    return Result(EXIT_USAGE, message="Use rice media --help.")


def lyrics_command(args, current: dict | None, ctx) -> Result:
    cfg = settings().get("lyrics") or {}
    if not cfg.get("enabled", True):
        return Result(EXIT_UNAVAILABLE, message="A consulta de letras está desativada na configuração.")
    title = args.title or (current or {}).get("track")
    artist = args.artist or (current or {}).get("artist")
    album = args.album or (current or {}).get("album")
    duration = args.duration
    if duration is None and current and current.get("duration_ms"):
        duration = round(current["duration_ms"] / 1000)
    if not title or not artist:
        return Result(EXIT_UNAVAILABLE, {"title": title, "artist": artist},
                      "Título ou artista indisponível. Informe --title e --artist.")
    result = lyrics.lookup(title, artist, album, duration, cfg)
    if result.get("error"):
        return Result(EXIT_UNAVAILABLE, result, result["error"])
    if not result.get("found"):
        return Result(EXIT_UNAVAILABLE, result, result.get("reason", "letra não encontrada"))
    lines = []
    if not ctx.json:
        if args.sync:
            if result.get("synced"):
                lines = [f"[{item['time_ms'] // 60000:02d}:{(item['time_ms'] // 1000) % 60:02d}.{item['time_ms'] % 1000:03d}] {item['text']}"
                         for item in lyrics.parse_lrc(result["synced"])]
            else:
                lines = ["A letra sincronizada não está disponível para esta faixa."]
        elif result.get("instrumental"):
            lines = ["Faixa instrumental."]
        elif result.get("plain"):
            lines = result["plain"].splitlines()
        else:
            lines = ["Letra em texto simples indisponível."]
    if args.sync:
        result["synced_lines"] = lyrics.parse_lrc(result.get("synced"))
    return Result(EXIT_OK, result, f"{result.get('track')} — {result.get('artist')} (LRCLIB)", lines)


def spotify_command(args, ctx) -> Result:
    action = args.spotify_action or "status"
    cfg = settings().get("spotify") or {}
    available, detail = spotify.secret_service_available()
    if action == "status":
        data = {
            "enabled": bool(cfg.get("enabled")),
            "client_id_configured": bool(cfg.get("client_id")),
            "secret_service": detail,
            "mpris_players": [],
            "authorized": False,
            "scopes": cfg.get("scopes"),
        }
        try:
            data["mpris_players"] = [mpris.short_name(name) for name in mpris.players() if "spotify" in name.lower()]
        except mpris.MprisError:
            pass
        if available:
            try:
                tokens = spotify.load_tokens()
                data["authorized"] = bool(tokens)
                if tokens:
                    data["granted_scope"] = tokens.get("scope")
            except spotify.SpotifyError as exc:
                data["token_error"] = str(exc)
        return Result(EXIT_OK, data)
    if not available:
        return Result(EXIT_UNAVAILABLE, message=f"Secret Service indisponível: {detail}. Tokens não serão gravados em arquivo.")
    try:
        if action == "login":
            if not cfg.get("client_id"):
                return Result(EXIT_UNAVAILABLE, message="Defina spotify.client_id em ~/.config/rice/media.local.yaml. "
                                                       "O Client ID vem de um aplicativo registrado no Spotify Developer Dashboard.")
            if not confirm("Autorizar o RICE a acessar sua conta do Spotify com os escopos configurados?", assume_yes=ctx.yes):
                return Result(EXIT_CONFIRMATION, message="Autorização cancelada; confirme com --yes.")
            scopes = list(cfg.get("scopes") or ["user-read-currently-playing", "user-read-playback-state"])
            if args.with_control and cfg.get("control_scope") not in scopes:
                scopes.append(cfg.get("control_scope", "user-modify-playback-state"))
            result = spotify.authorize(cfg["client_id"], cfg.get("redirect_uri", "http://127.0.0.1:8765/callback"), scopes,
                                       open_browser=not args.no_browser)
            return Result(EXIT_OK, result, "Spotify autorizado. Os tokens foram guardados no Secret Service.")
        if action == "logout":
            if not confirm("Remover os tokens do Spotify do Secret Service?", assume_yes=ctx.yes):
                return Result(EXIT_CONFIRMATION, message="Operação cancelada; confirme com --yes.")
            return Result(EXIT_OK, {"removed": spotify.delete_tokens()})
        if action == "current":
            return Result(EXIT_OK, spotify.currently_playing())
        if action == "devices":
            data = spotify.api("/me/player/devices") or {}
            return Result(EXIT_OK, [
                {"id": d.get("id"), "name": d.get("name"), "type": d.get("type"), "active": d.get("is_active"),
                 "volume_percent": d.get("volume_percent"), "restricted": d.get("is_restricted")}
                for d in data.get("devices") or []
            ])
        if action == "control":
            tokens = spotify.load_tokens() or {}
            if "user-modify-playback-state" not in str(tokens.get("scope", "")).split():
                return Result(EXIT_UNAVAILABLE, message="O escopo user-modify-playback-state não foi autorizado. "
                                                       "Use rice media spotify login --with-control, ou controle a reprodução por MPRIS.")
            endpoints = {
                "play": ("/me/player/play", "PUT"),
                "pause": ("/me/player/pause", "PUT"),
                "next": ("/me/player/next", "POST"),
                "previous": ("/me/player/previous", "POST"),
            }
            path, method = endpoints[args.operation]
            if ctx.dry_run:
                return Result(EXIT_OK, message=f"Dry-run: {method} {path}")
            spotify.api(path, method)
            return Result(EXIT_OK, message=f"Spotify: {args.operation}")
    except spotify.SpotifyError as exc:
        code = EXIT_UNAVAILABLE if exc.status in {401, 403, 404, 429, None} else EXIT_ERROR
        return Result(code, {"http_status": exc.status, "retry_after": exc.retry_after}, str(exc))
    return Result(EXIT_USAGE, message="Use rice media spotify --help.")


def checks(ctx) -> list[dict]:
    items = [doctor_item(MODULE, "playerctl", "OK" if command_exists("playerctl") else "WARNING",
                         "disponível" if command_exists("playerctl") else "ausente; o módulo usa o D-Bus diretamente")]
    try:
        names = mpris.players()
        items.append(doctor_item(MODULE, "Players MPRIS", "OK" if names else "NOT_AVAILABLE",
                                 ", ".join(mpris.short_name(n) for n in names) if names else "nenhum player em execução"))
    except mpris.MprisError as exc:
        items.append(doctor_item(MODULE, "Players MPRIS", "ERROR", str(exc)))
    available, detail = spotify.secret_service_available()
    items.append(doctor_item(MODULE, "Secret Service para tokens", "OK" if available else "NOT_AVAILABLE", detail))
    cfg = settings().get("spotify") or {}
    items.append(doctor_item(MODULE, "Spotify Web API", "OK" if cfg.get("client_id") else "NOT_AVAILABLE",
                             "Client ID configurado" if cfg.get("client_id") else "opcional; Client ID não configurado. A integração principal usa MPRIS."))
    items.append(doctor_item(MODULE, "Letras LRCLIB", "NOT_TESTED", "a consulta externa só ocorre quando rice media lyrics é executado"))
    usage = artwork.usage()
    items.append(doctor_item(MODULE, "Cache de capas", "OK", f"{usage['files']} arquivo(s), {usage['bytes']} bytes em {usage['directory']}"))
    return items
