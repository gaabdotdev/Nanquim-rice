"""Adaptadores D-Bus: MPRIS, NetworkManager, UPower, perfis de energia e notificações."""

from __future__ import annotations

import threading
from typing import Any

from rice_core.logging.logger import write as log


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    try:
        return str(value)
    except Exception:
        return None


class DBusAdapters:
    """Um único loop GLib atende os sinais D-Bus das fontes disponíveis."""

    name = "dbus"

    def __init__(self, bus) -> None:
        self.bus = bus
        self.sources: dict[str, str] = {}
        self._players: dict[str, dict[str, Any]] = {}
        self._loop = None
        self._nm_state: int | None = None
        self.available = False
        self.error = ""

    def start(self) -> threading.Thread | None:
        try:
            import dbus  # noqa: F401
            from dbus.mainloop.glib import DBusGMainLoop
            from gi.repository import GLib  # noqa: F401
        except ImportError as exc:
            self.error = f"dependência D-Bus indisponível: {exc}"
            return None
        DBusGMainLoop(set_as_default=True)
        thread = threading.Thread(target=self._run, name="rice-events-dbus", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        if self._loop is not None:
            self._loop.quit()

    def _run(self) -> None:
        import dbus
        from gi.repository import GLib

        try:
            session = dbus.SessionBus()
            system = dbus.SystemBus()
        except Exception as exc:
            self.error = str(exc)
            return
        self.available = True
        self._loop = GLib.MainLoop()

        session.add_signal_receiver(
            self._on_name_owner,
            signal_name="NameOwnerChanged",
            dbus_interface="org.freedesktop.DBus",
            bus_name="org.freedesktop.DBus",
        )
        session.add_signal_receiver(
            self._on_properties,
            signal_name="PropertiesChanged",
            dbus_interface="org.freedesktop.DBus.Properties",
            sender_keyword="sender",
            path_keyword="path",
        )
        self.sources["mpris"] = "inscrito em NameOwnerChanged e PropertiesChanged"

        try:
            for name in session.list_names():
                name = str(name)
                if name.startswith("org.mpris.MediaPlayer2."):
                    self._players[name] = {"status": None, "track_id": None, "title": None}
            self._session = session
        except Exception as exc:
            self.sources["mpris"] = f"erro: {exc}"

        try:
            system.add_signal_receiver(
                self._on_nm_state,
                signal_name="StateChanged",
                dbus_interface="org.freedesktop.NetworkManager",
                path="/org/freedesktop/NetworkManager",
            )
            system.add_signal_receiver(
                self._on_nm_properties,
                signal_name="PropertiesChanged",
                dbus_interface="org.freedesktop.DBus.Properties",
                path_keyword="path",
            )
            self.sources["networkmanager"] = "inscrito em StateChanged e PropertiesChanged"
        except Exception as exc:
            self.sources["networkmanager"] = f"indisponível: {exc}"

        try:
            system.add_signal_receiver(
                self._on_upower,
                signal_name="PropertiesChanged",
                dbus_interface="org.freedesktop.DBus.Properties",
                bus_name="org.freedesktop.UPower",
                path_keyword="path",
            )
            self.sources["upower"] = "inscrito em PropertiesChanged"
        except Exception as exc:
            self.sources["upower"] = f"indisponível: {exc}"

        try:
            system.add_signal_receiver(
                self._on_power_profile,
                signal_name="PropertiesChanged",
                dbus_interface="org.freedesktop.DBus.Properties",
                bus_name="net.hadess.PowerProfiles",
                path="/net/hadess/PowerProfiles",
            )
            self.sources["power-profiles-daemon"] = "inscrito em PropertiesChanged de ActiveProfile"
        except Exception as exc:
            self.sources["power-profiles-daemon"] = f"indisponível: {exc}"

        try:
            system.add_signal_receiver(
                self._on_unit_properties,
                signal_name="PropertiesChanged",
                dbus_interface="org.freedesktop.DBus.Properties",
                bus_name="org.freedesktop.systemd1",
                path_keyword="path",
            )
            self.sources["systemd"] = "inscrito em PropertiesChanged das unidades"
        except Exception as exc:
            self.sources["systemd"] = f"indisponível: {exc}"

        # Chamadas Notify só podem ser observadas com permissão de monitoramento.
        try:
            session.add_match_string("eavesdrop='true',interface='org.freedesktop.Notifications',member='Notify'")
            session.add_message_filter(self._on_message)
            self.sources["notifications"] = "monitorando chamadas Notify"
        except Exception as exc:
            self.sources["notifications"] = f"indisponível: {exc}"

        try:
            session.add_signal_receiver(
                self._on_screensaver,
                signal_name="ActiveChanged",
                dbus_interface="org.freedesktop.ScreenSaver",
            )
            self.sources["session"] = "inscrito em org.freedesktop.ScreenSaver.ActiveChanged"
        except Exception as exc:
            self.sources["session"] = f"indisponível: {exc}"

        self._loop.run()

    def _player_name(self, sender: str) -> str | None:
        session = getattr(self, "_session", None)
        if session is None:
            return None
        try:
            import dbus

            names = session.call_blocking(
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "ListNames",
                "",
                (),
            )
            for name in names:
                name = str(name)
                if not name.startswith("org.mpris.MediaPlayer2."):
                    continue
                owner = session.call_blocking(
                    "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                    "GetNameOwner", "s", (name,),
                )
                if str(owner) == str(sender):
                    return name
        except Exception:
            return None
        return None

    def _on_name_owner(self, name, old_owner, new_owner) -> None:
        name = str(name)
        if not name.startswith("org.mpris.MediaPlayer2.") or name.endswith(".playerctld"):
            return
        player = name.removeprefix("org.mpris.MediaPlayer2.")
        if str(new_owner) and not str(old_owner):
            self._players[name] = {"status": None, "track_id": None, "title": None}
            self.bus.publish("media.player.appeared", "mpris", {"player": player, "bus_name": name})
        elif str(old_owner) and not str(new_owner):
            self._players.pop(name, None)
            self.bus.publish("media.player.disappeared", "mpris", {"player": player, "bus_name": name})

    def _on_properties(self, interface, changed, invalidated, sender=None, path=None) -> None:
        if str(interface) != "org.mpris.MediaPlayer2.Player":
            return
        changed = _plain(dict(changed))
        player_name = self._player_name(str(sender)) if sender else None
        if player_name is None:
            return
        if player_name.endswith(".playerctld"):
            return
        player = player_name.removeprefix("org.mpris.MediaPlayer2.")
        state = self._players.setdefault(player_name, {"status": None, "track_id": None, "title": None})

        if "Metadata" in changed and isinstance(changed["Metadata"], dict):
            metadata = changed["Metadata"]
            track_id = str(metadata.get("mpris:trackid") or "")
            title = metadata.get("xesam:title")
            artists = metadata.get("xesam:artist") or []
            if isinstance(artists, str):
                artists = [artists]
            identity = (track_id, title, tuple(artists))
            previous = (state.get("track_id"), state.get("title"), tuple(state.get("artists") or []))
            if identity != previous and (title or track_id):
                self.bus.publish("media.track.changed", "mpris", {
                    "player": player,
                    "title": title,
                    "artist": list(artists),
                    "album": metadata.get("xesam:album"),
                    "track_id": track_id or None,
                    "art_url": metadata.get("mpris:artUrl"),
                })
            state.update({"track_id": track_id, "title": title, "artists": list(artists)})

        if "PlaybackStatus" in changed:
            status = str(changed["PlaybackStatus"])
            previous = state.get("status")
            if status != previous:
                payload = {"player": player, "status": status.lower(), "previous": (previous or "").lower() or None}
                if status == "Playing":
                    event = "media.playback.resumed" if previous == "Paused" else "media.playback.started"
                elif status == "Paused":
                    event = "media.playback.paused"
                else:
                    event = "media.playback.stopped"
                self.bus.publish(event, "mpris", payload)
            state["status"] = status

    def _on_nm_state(self, state) -> None:
        state = int(state)
        previous = self._nm_state
        self._nm_state = state
        names = {
            10: "asleep", 20: "disconnected", 30: "disconnecting", 40: "connecting",
            50: "connected-local", 60: "connected-site", 70: "connected-global",
        }
        payload = {"state": names.get(state, str(state)), "state_code": state, "previous_code": previous}
        if state == 70 and previous != 70:
            self.bus.publish("network.connected", "networkmanager", payload)
        elif state in {20, 10} and previous not in {20, 10, None}:
            self.bus.publish("network.disconnected", "networkmanager", payload)
        else:
            self.bus.publish("network.state.changed", "networkmanager", payload)

    def _on_nm_properties(self, interface, changed, invalidated, path=None) -> None:
        interface = str(interface)
        changed = dict(changed)
        if interface == "org.freedesktop.NetworkManager.AccessPoint" and "Strength" in changed:
            self.bus.publish("network.signal.changed", "networkmanager", {
                "access_point": str(path),
                "strength": int(changed["Strength"]),
            })
        elif interface == "org.freedesktop.NetworkManager.Device" and "State" in changed:
            self.bus.publish("network.state.changed", "networkmanager", {
                "device": str(path),
                "device_state": int(changed["State"]),
            })

    def _on_upower(self, interface, changed, invalidated, path=None) -> None:
        interface = str(interface)
        changed = _plain(dict(changed))
        if interface == "org.freedesktop.UPower.Device":
            payload = {"device": str(path), **{key: changed[key] for key in changed if key in {"Percentage", "State", "WarningLevel", "IsPresent"}}}
            if changed.get("WarningLevel") in {3, 4, 5} or str(changed.get("WarningLevel")) in {"Low", "Critical", "Action"}:
                self.bus.publish("battery.low", "upower", payload)
            elif changed.get("State") == 1:
                self.bus.publish("battery.charging", "upower", payload)
            elif payload.keys() - {"device"}:
                self.bus.publish("battery.changed", "upower", payload)
        elif interface == "org.freedesktop.UPower" and "OnBattery" in changed:
            self.bus.publish("battery.changed", "upower", {"on_battery": bool(changed["OnBattery"])})
        if "ActiveProfile" in changed:
            self.bus.publish("power.profile.changed", "power-profiles-daemon", {"profile": str(changed["ActiveProfile"])})

    def _on_power_profile(self, interface, changed, invalidated) -> None:
        if str(interface) != "net.hadess.PowerProfiles":
            return
        changed = _plain(dict(changed))
        if "ActiveProfile" in changed:
            self.bus.publish("power.profile.changed", "power-profiles-daemon", {"profile": str(changed["ActiveProfile"])})

    def _on_unit_properties(self, interface, changed, invalidated, path=None) -> None:
        if str(interface) != "org.freedesktop.systemd1.Unit":
            return
        changed = dict(changed)
        if str(changed.get("ActiveState", "")) == "failed":
            unit = str(path).rsplit("/", 1)[-1]
            self.bus.publish("system.service.failed", "systemd", {"unit_path": str(path), "unit": unit})

    def _on_message(self, connection, message) -> None:
        try:
            import dbus

            if message.get_interface() == "org.freedesktop.Notifications" and message.get_member() == "Notify":
                args = message.get_args_list()
                payload = {
                    "app_name": str(args[0]) if len(args) > 0 else None,
                    "replaces_id": int(args[1]) if len(args) > 1 else None,
                    "summary": str(args[3]) if len(args) > 3 else None,
                }
                hints = dict(args[6]) if len(args) > 6 else {}
                if "urgency" in hints:
                    payload["urgency"] = int(hints["urgency"])
                self.bus.publish("notification.received", "notifications", payload)
            elif isinstance(message, dbus.lowlevel.SignalMessage) and message.get_member() == "NotificationClosed":
                args = message.get_args_list()
                self.bus.publish("notification.closed", "notifications", {
                    "id": int(args[0]) if args else None,
                    "reason": int(args[1]) if len(args) > 1 else None,
                })
        except Exception as exc:
            log("warning", "falha ao interpretar notificação", error=str(exc))
        return

    def _on_screensaver(self, active) -> None:
        self.bus.publish("session.locked" if bool(active) else "session.unlocked", "session", {"active": bool(active)})
