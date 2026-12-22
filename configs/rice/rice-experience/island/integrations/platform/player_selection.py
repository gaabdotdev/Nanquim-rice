"""Seleção determinística do player MPRIS ativo."""

from __future__ import annotations

PREFIX = "org.mpris.MediaPlayer2."


def short_name(bus_name: str) -> str:
    return bus_name.removeprefix(PREFIX)


def select_player(players: list[dict], *, manual: str | None = None, preferred: str | None = None,
                  current: str | None = None) -> str | None:
    """Escolhe o player ativo.

    Ordem:
    1. seleção manual, quando o player escolhido está disponível;
    2. player preferido na configuração do módulo media, quando está disponível e tocando,
       ou quando nenhum player está tocando;
    3. player atual, se continuar tocando;
    4. player tocando, em ordem alfabética do nome no barramento;
    5. player atual, se continuar disponível;
    6. player pausado com faixa, em ordem alfabética;
    7. primeiro player disponível, em ordem alfabética.
    """
    available = {item["bus_name"]: item for item in players if item.get("bus_name") and not item["bus_name"].endswith(".playerctld")}
    if not available:
        return None

    def matches(wanted: str | None) -> str | None:
        if not wanted:
            return None
        for name in sorted(available):
            short = short_name(name)
            if name == wanted or short == wanted or short.startswith(wanted + "."):
                return name
        return None

    chosen = matches(manual)
    if chosen:
        return chosen

    playing = sorted(name for name, item in available.items() if item.get("status") == "playing")

    preferred_name = matches(preferred)
    if preferred_name and (preferred_name in playing or not playing):
        return preferred_name

    if current in playing:
        return current
    if playing:
        return playing[0]
    if current in available:
        return current

    paused = sorted(name for name, item in available.items() if item.get("status") == "paused" and item.get("track"))
    if paused:
        return paused[0]
    return sorted(available)[0]
