#!/usr/bin/env python3
"""Testes da seleção determinística do player MPRIS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "integrations" / "platform"))

from player_selection import select_player  # noqa: E402

PREFIX = "org.mpris.MediaPlayer2."


def player(name, status="paused", track="Faixa"):
    return {"bus_name": PREFIX + name, "player": name, "status": status, "track": track}


class PlayerSelectionTest(unittest.TestCase):
    def test_no_players(self):
        self.assertIsNone(select_player([]))

    def test_playerctld_is_ignored(self):
        self.assertIsNone(select_player([player("playerctld", "playing")]))

    def test_manual_selection_wins(self):
        players = [player("brave.instance1", "playing"), player("spotify", "paused")]
        self.assertEqual(select_player(players, manual="spotify"), PREFIX + "spotify")

    def test_missing_manual_selection_falls_back(self):
        players = [player("brave.instance1", "playing")]
        self.assertEqual(select_player(players, manual="spotify"), PREFIX + "brave.instance1")

    def test_preferred_playing_player(self):
        players = [player("brave.instance1", "playing"), player("spotify", "playing")]
        self.assertEqual(select_player(players, preferred="spotify"), PREFIX + "spotify")

    def test_preferred_paused_yields_to_playing_player(self):
        players = [player("brave.instance1", "playing"), player("spotify", "paused")]
        self.assertEqual(select_player(players, preferred="spotify"), PREFIX + "brave.instance1")

    def test_current_player_kept_while_playing(self):
        players = [player("alpha", "playing"), player("zeta", "playing")]
        self.assertEqual(select_player(players, current=PREFIX + "zeta"), PREFIX + "zeta")

    def test_playing_players_are_ordered_by_name(self):
        players = [player("zeta", "playing"), player("alpha", "playing")]
        self.assertEqual(select_player(players), PREFIX + "alpha")

    def test_current_paused_player_kept_when_nothing_plays(self):
        players = [player("alpha", "paused"), player("zeta", "paused")]
        self.assertEqual(select_player(players, current=PREFIX + "zeta"), PREFIX + "zeta")

    def test_paused_player_with_track(self):
        players = [player("alpha", "stopped", None), player("zeta", "paused")]
        self.assertEqual(select_player(players), PREFIX + "zeta")

    def test_spotify_name_matches_prefix(self):
        players = [player("spotify", "playing")]
        self.assertEqual(select_player(players, manual="spotify"), PREFIX + "spotify")

    def test_repeated_selection_is_stable(self):
        players = [player("zeta", "playing"), player("alpha", "playing"), player("spotify", "paused")]
        results = {select_player(list(reversed(players))) for _ in range(5)}
        self.assertEqual(results, {PREFIX + "alpha"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
