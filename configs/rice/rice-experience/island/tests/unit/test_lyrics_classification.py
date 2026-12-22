#!/usr/bin/env python3
"""Classificação das respostas de letras usada pelo adaptador da ilha.

As respostas são fixtures. Nenhuma consulta externa é feita.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLATFORM = Path(__file__).resolve().parents[2] / "integrations" / "platform"


def load_bridge():
    spec = importlib.util.spec_from_file_location("rice_island_bridge_test", PLATFORM / "bridge.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


bridge = load_bridge()


class LyricsClassificationTest(unittest.TestCase):
    def test_synchronized(self):
        data = {"found": True, "provider": "lrclib", "synced_lines": [{"time_ms": 0, "text": "um"}, {"time_ms": 1200, "text": "dois"}], "cached": True}
        result = bridge.classify_lyrics(data, {"ok": True}, "lrclib")
        self.assertEqual(result["state"], "synchronized")
        self.assertEqual(len(result["lines"]), 2)
        self.assertTrue(result["cached"])

    def test_synchronized_from_lrc_text(self):
        data = {"found": True, "synced": "[00:01.00]primeira\n[00:02.50]segunda"}
        result = bridge.classify_lyrics(data, {"ok": True}, "lrclib")
        self.assertEqual(result["state"], "synchronized")
        self.assertEqual(result["lines"][1]["time_ms"], 2500)

    def test_static(self):
        result = bridge.classify_lyrics({"found": True, "plain": "linha um\nlinha dois"}, {"ok": True}, "lrclib")
        self.assertEqual(result["state"], "static")
        self.assertEqual([line["text"] for line in result["lines"]], ["linha um", "linha dois"])

    def test_instrumental(self):
        result = bridge.classify_lyrics({"found": True, "instrumental": True}, {"ok": True}, "lrclib")
        self.assertEqual(result["state"], "static")
        self.assertTrue(result["instrumental"])

    def test_not_found(self):
        result = bridge.classify_lyrics({"found": False, "reason": "nenhuma letra encontrada"}, {"ok": False}, "lrclib")
        self.assertEqual(result["state"], "not_found")

    def test_unavailable(self):
        result = bridge.classify_lyrics({"error": "serviço indisponível: timed out"}, {}, "lrclib")
        self.assertEqual(result["state"], "unavailable")

    def test_error(self):
        result = bridge.classify_lyrics({"error": "resposta inesperada"}, {}, "lrclib")
        self.assertEqual(result["state"], "error")

    def test_found_without_text(self):
        result = bridge.classify_lyrics({"found": True}, {"ok": True}, "lrclib")
        self.assertEqual(result["state"], "available")

    def test_invalid_api_response(self):
        state = {"track": "Faixa", "artist": "Artista", "duration_ms": 100000}
        with mock.patch.object(bridge.CORE, "call", return_value={"ok": True, "data": "texto inválido"}):
            self.assertEqual(bridge.lyrics_lookup(state)["state"], "error")

    def test_api_error(self):
        state = {"track": "Faixa", "artist": "Artista"}
        with mock.patch.object(bridge.CORE, "call", return_value={"ok": False, "error": {"code": -32602}}):
            self.assertEqual(bridge.lyrics_lookup(state)["state"], "error")

    def test_missing_artist_does_not_query(self):
        with mock.patch.object(bridge.CORE, "call") as call:
            result = bridge.lyrics_lookup({"track": "Faixa", "artist": None})
        self.assertEqual(result["state"], "not_found")
        call.assert_not_called()

    def test_disabled_provider(self):
        with mock.patch.dict(bridge.SETTINGS, {"lyrics": {"enabled": False, "provider": "lrclib"}}):
            result = bridge.lyrics_lookup({"track": "Faixa", "artist": "Artista"})
        self.assertEqual(result["state"], "unavailable")

    def test_lookup_uses_core_api(self):
        response = {"ok": True, "data": {"found": True, "provider": "lrclib", "plain": "letra"}}
        with mock.patch.object(bridge.CORE, "call", return_value=response) as call:
            result = bridge.lyrics_lookup({"track": "Faixa", "artist": "Artista", "album": "Álbum", "duration_ms": 200000})
        self.assertEqual(result["state"], "static")
        method, params = call.call_args.args[:2]
        self.assertEqual(method, "media.lyrics")
        self.assertEqual(params["duration"], 200)
        self.assertTrue(params["sync"])


class NotificationTextTest(unittest.TestCase):
    def test_markup_removed(self):
        self.assertEqual(bridge.clean("<b>Título</b> &amp; texto"), "Título & texto")

    def test_invalid_content(self):
        self.assertEqual(bridge.clean({"unexpected": True}), "")
        self.assertEqual(bridge.clean(None), "")

    def test_control_characters_removed(self):
        self.assertEqual(bridge.clean("a\x00b\x07c"), "abc")

    def test_long_text_truncated(self):
        text = bridge.clean("x" * 500, 40)
        self.assertEqual(len(text), 40)
        self.assertTrue(text.endswith("…"))

    def test_icon_missing(self):
        self.assertIsNone(bridge.resolve_icon("icone-que-nao-existe-rice-island", {}))

    def test_icon_from_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "icon.png"
            path.write_bytes(b"png")
            self.assertEqual(bridge.resolve_icon(str(path), {}), str(path))
            self.assertEqual(bridge.resolve_icon("file://" + str(path), {}), str(path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
