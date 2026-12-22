#!/usr/bin/env python3
"""Players MPRIS fictícios em um barramento D-Bus isolado.

Usado pelos testes de integração para exercitar o adaptador da ilha sem
alterar a reprodução dos players reais. Comandos recebidos pela entrada padrão:

  track <player> <título>       troca a faixa
  status <player> <estado>      altera Playing, Paused ou Stopped
  quit <player>                 remove o player do barramento
  start <player>                registra o player novamente
  artwork <player> <url>        define a capa
  caps <player> <next> <prev>   define CanGoNext e CanGoPrevious com 0 ou 1
"""

from __future__ import annotations

import json
import sys
import threading

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

PATH = "/org/mpris/MediaPlayer2"
PLAYER = "org.mpris.MediaPlayer2.Player"
ROOT = "org.mpris.MediaPlayer2"
PROPS = "org.freedesktop.DBus.Properties"


def log(message: dict) -> None:
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


class FakePlayer(dbus.service.Object):
    def __init__(self, bus, name: str, title: str, artist: str, identity: str) -> None:
        # Cada player usa a própria conexão, porque o caminho do objeto é o mesmo.
        connection = dbus.SessionBus(private=True)
        super().__init__(connection, PATH)
        self.bus = connection
        self.short = name
        self.bus_name = dbus.service.BusName("org.mpris.MediaPlayer2." + name, connection, do_not_queue=True)
        self.identity = identity
        self.status = "Playing"
        self.position = 5_000_000
        self.track_number = 1
        self.title = title
        self.artist = artist
        self.art = ""
        self.can_next = True
        self.can_previous = True
        self.can_seek = True
        self.calls: list[str] = []

    def metadata(self):
        data = {
            "mpris:trackid": dbus.ObjectPath(f"/org/rice/test/track/{self.track_number}"),
            "xesam:title": self.title,
            "xesam:artist": dbus.Array([self.artist] if self.artist else [], signature="s"),
            "xesam:album": "Álbum de teste",
            "mpris:length": dbus.Int64(180_000_000),
        }
        if self.art:
            data["mpris:artUrl"] = self.art
        return dbus.Dictionary(data, signature="sv")

    def props(self, interface):
        if interface == ROOT:
            return {"Identity": self.identity, "CanQuit": False, "CanRaise": False}
        return {
            "PlaybackStatus": self.status,
            "Metadata": self.metadata(),
            "Position": dbus.Int64(self.position),
            "Rate": dbus.Double(1.0),
            "CanControl": True,
            "CanPlay": True,
            "CanPause": True,
            "CanSeek": self.can_seek,
            "CanGoNext": self.can_next,
            "CanGoPrevious": self.can_previous,
            "Volume": dbus.Double(1.0),
        }

    @dbus.service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, interface, name):
        return self.props(interface)[name]

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        return dbus.Dictionary(self.props(interface), signature="sv")

    @dbus.service.method(PROPS, in_signature="ssv")
    def Set(self, interface, name, value):
        pass

    @dbus.service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, interface, changed, invalidated):
        pass

    @dbus.service.signal(PLAYER, signature="x")
    def Seeked(self, position):
        pass

    def changed(self):
        self.PropertiesChanged(PLAYER, dbus.Dictionary({"PlaybackStatus": self.status, "Metadata": self.metadata()}, signature="sv"), dbus.Array([], signature="s"))

    def record(self, name):
        self.calls.append(name)
        log({"fake": self.short, "call": name})

    @dbus.service.method(PLAYER)
    def Play(self):
        self.record("Play")
        self.status = "Playing"
        self.changed()

    @dbus.service.method(PLAYER)
    def Pause(self):
        self.record("Pause")
        self.status = "Paused"
        self.changed()

    @dbus.service.method(PLAYER)
    def PlayPause(self):
        self.record("PlayPause")
        self.status = "Paused" if self.status == "Playing" else "Playing"
        self.changed()

    @dbus.service.method(PLAYER)
    def Next(self):
        self.record("Next")
        self.track_number += 1
        self.title = f"{self.title.split(' #')[0]} #{self.track_number}"
        self.position = 0
        self.changed()

    @dbus.service.method(PLAYER)
    def Previous(self):
        self.record("Previous")
        self.track_number = max(1, self.track_number - 1)
        self.title = f"{self.title.split(' #')[0]} #{self.track_number}"
        self.changed()

    @dbus.service.method(PLAYER, in_signature="ox")
    def SetPosition(self, track, position):
        self.record(f"SetPosition:{int(position)}")
        self.position = int(position)
        self.Seeked(dbus.Int64(self.position))

    @dbus.service.method(PLAYER)
    def Stop(self):
        self.status = "Stopped"
        self.changed()

    def release(self):
        self.remove_from_connection()
        del self.bus_name
        self.bus.close()


class FakeNotificationServer(dbus.service.Object):
    """Servidor de notificações fictício, apenas no barramento isolado."""

    def __init__(self, bus) -> None:
        super().__init__(bus, "/org/freedesktop/Notifications")
        self.bus_name = dbus.service.BusName("org.freedesktop.Notifications", bus, do_not_queue=True)
        self.next_id = 0

    @dbus.service.method("org.freedesktop.Notifications", in_signature="susssasa{sv}i", out_signature="u")
    def Notify(self, app_name, replaces_id, app_icon, summary, body, actions, hints, timeout):
        if replaces_id:
            return dbus.UInt32(replaces_id)
        self.next_id += 1
        return dbus.UInt32(self.next_id)

    @dbus.service.method("org.freedesktop.Notifications", in_signature="u")
    def CloseNotification(self, notification_id):
        self.NotificationClosed(dbus.UInt32(notification_id), dbus.UInt32(3))

    @dbus.service.signal("org.freedesktop.Notifications", signature="uu")
    def NotificationClosed(self, notification_id, reason):
        pass

    @dbus.service.method("org.freedesktop.Notifications", out_signature="ssss")
    def GetServerInformation(self):
        return "fake", "rice", "1", "1.2"

    @dbus.service.method("org.freedesktop.Notifications", out_signature="as")
    def GetCapabilities(self):
        return dbus.Array(["body"], signature="s")


def main() -> int:
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    notifications = FakeNotificationServer(bus)  # noqa: F841
    players: dict[str, FakePlayer] = {}
    definitions = {
        "spotify": ("Faixa do Spotify", "Artista do Spotify", "Spotify"),
        "outro.instance1": ("Faixa de outro player", "Outro artista", "Outro"),
    }
    for name, (title, artist, identity) in definitions.items():
        players[name] = FakePlayer(bus, name, title, artist, identity)
    players["outro.instance1"].status = "Paused"
    log({"fake": "ready", "players": sorted(players)})

    loop = GLib.MainLoop()

    def handle(line: str) -> bool:
        parts = line.strip().split(" ", 3)
        if not parts or not parts[0]:
            return False
        command = parts[0]
        name = parts[1] if len(parts) > 1 else ""
        player = players.get(name)
        try:
            if command == "track" and player:
                player.title = parts[2] if len(parts) == 3 else " ".join(parts[2:])
                player.track_number += 1
                player.position = 0
                player.changed()
            elif command == "status" and player:
                player.status = parts[2]
                player.changed()
            elif command == "quit" and player:
                player.release()
                del players[name]
            elif command == "start" and name in definitions and name not in players:
                title, artist, identity = definitions[name]
                players[name] = FakePlayer(bus, name, title, artist, identity)
            elif command == "artwork" and player:
                player.art = parts[2] if len(parts) > 2 else ""
                player.changed()
            elif command == "caps" and player:
                player.can_next = parts[2] == "1"
                player.can_previous = parts[3] == "1"
                player.changed()
            elif command == "notify":
                pass
            elif command == "exit":
                loop.quit()
        except Exception as exc:  # noqa: BLE001
            log({"fake": "error", "error": str(exc)})
        return False

    def reader() -> None:
        for line in sys.stdin:
            GLib.idle_add(handle, line)
        GLib.idle_add(loop.quit)

    threading.Thread(target=reader, daemon=True).start()
    loop.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
