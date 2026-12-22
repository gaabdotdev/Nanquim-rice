"""Acesso aos players MPRIS pelo D-Bus da sessão."""

from __future__ import annotations

from typing import Any

PREFIX = "org.mpris.MediaPlayer2."
PATH = "/org/mpris/MediaPlayer2"
PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
ROOT_IFACE = "org.mpris.MediaPlayer2"


class MprisError(RuntimeError):
    pass


def _bus():
    try:
        import dbus
    except ImportError as exc:
        raise MprisError("python3-dbus não está disponível") from exc
    try:
        return dbus, dbus.SessionBus()
    except Exception as exc:
        raise MprisError(f"D-Bus da sessão indisponível: {exc}") from exc


def plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)) or type(value).__name__ == "Array":
        return [plain(item) for item in value]
    if isinstance(value, bool) or type(value).__name__ == "Boolean":
        return bool(value)
    if isinstance(value, int) or type(value).__name__ in {"Int16", "Int32", "Int64", "UInt16", "UInt32", "UInt64", "Byte"}:
        return int(value)
    if isinstance(value, float) or type(value).__name__ == "Double":
        return float(value)
    if value is None:
        return None
    return str(value)


def players() -> list[str]:
    _dbus, bus = _bus()
    names = [str(name) for name in bus.list_names()]
    return sorted(name for name in names if name.startswith(PREFIX) and name != PREFIX + "playerctld")


def short_name(bus_name: str) -> str:
    return bus_name.removeprefix(PREFIX)


def properties(bus_name: str, interface: str = PLAYER_IFACE) -> dict:
    dbus, bus = _bus()
    try:
        obj = bus.get_object(bus_name, PATH)
        props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
        return plain(dict(props.GetAll(interface)))
    except Exception as exc:
        raise MprisError(f"Não foi possível consultar {bus_name}: {exc}") from exc


def call(bus_name: str, method: str, *args) -> None:
    dbus, bus = _bus()
    try:
        obj = bus.get_object(bus_name, PATH)
        getattr(dbus.Interface(obj, PLAYER_IFACE), method)(*args)
    except Exception as exc:
        raise MprisError(f"{method} falhou em {bus_name}: {exc}") from exc


def set_property(bus_name: str, name: str, value) -> None:
    dbus, bus = _bus()
    try:
        obj = bus.get_object(bus_name, PATH)
        dbus.Interface(obj, "org.freedesktop.DBus.Properties").Set(PLAYER_IFACE, name, value)
    except Exception as exc:
        raise MprisError(f"Não foi possível alterar {name} em {bus_name}: {exc}") from exc


def choose(preferred: str | None = None) -> str | None:
    names = players()
    if not names:
        return None
    if preferred:
        for name in names:
            if short_name(name) == preferred or short_name(name).startswith(preferred + ".") or preferred in short_name(name):
                return name
    playing = []
    for name in names:
        try:
            if properties(name).get("PlaybackStatus") == "Playing":
                playing.append(name)
        except MprisError:
            continue
    return (playing or names)[0]


def now_playing(bus_name: str) -> dict:
    props = properties(bus_name)
    root = {}
    try:
        root = properties(bus_name, ROOT_IFACE)
    except MprisError:
        pass
    metadata = props.get("Metadata") or {}
    artists = metadata.get("xesam:artist") or []
    if isinstance(artists, str):
        artists = [artists]
    album_artists = metadata.get("xesam:albumArtist") or []
    if isinstance(album_artists, str):
        album_artists = [album_artists]
    length = metadata.get("mpris:length")
    position = props.get("Position")
    return {
        "player": short_name(bus_name),
        "bus_name": bus_name,
        "identity": root.get("Identity"),
        "status": str(props.get("PlaybackStatus", "Stopped")).lower(),
        "track": metadata.get("xesam:title"),
        "artist": ", ".join(str(a) for a in artists) if artists else None,
        "artists": [str(a) for a in artists],
        "album": metadata.get("xesam:album"),
        "album_artist": ", ".join(str(a) for a in album_artists) if album_artists else None,
        "duration_ms": int(length) // 1000 if isinstance(length, int) and length > 0 else None,
        "position_ms": int(position) // 1000 if isinstance(position, int) else None,
        "track_id": metadata.get("mpris:trackid"),
        "url": metadata.get("xesam:url"),
        "art_url": metadata.get("mpris:artUrl"),
        "volume": props.get("Volume"),
        "can_control": props.get("CanControl"),
        "can_seek": props.get("CanSeek"),
        "can_go_next": props.get("CanGoNext"),
        "can_go_previous": props.get("CanGoPrevious"),
        "track_number": metadata.get("xesam:trackNumber"),
    }
