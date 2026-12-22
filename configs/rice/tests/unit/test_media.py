"""Correspondência de letras, formato LRC e estado do Spotify, sem chamadas externas."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modules" / "media" / "python"))
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402

import lyrics  # noqa: E402
import mpris  # noqa: E402


class LyricsTests(unittest.TestCase):
    def test_confident_match_requires_title_artist_and_duration(self):
        candidate = {"trackName": "Faixa de Teste", "artistName": "Artista", "albumName": "Álbum", "duration": 200}
        match = lyrics.score(candidate, "Faixa de Teste", "Artista", "Álbum", 201, 3)
        self.assertTrue(match["confident"])

    def test_different_duration_is_not_confident(self):
        candidate = {"trackName": "Faixa de Teste", "artistName": "Artista", "duration": 260}
        match = lyrics.score(candidate, "Faixa de Teste", "Artista", None, 200, 3)
        self.assertFalse(match["confident"])

    def test_matching_album_confirms_different_duration(self):
        candidate = {"trackName": "Faixa de Teste", "artistName": "Artista", "albumName": "Álbum", "duration": 210}
        match = lyrics.score(candidate, "Faixa de Teste", "Artista", "Álbum", 200, 3)
        self.assertTrue(match["album_match"])
        self.assertEqual(match["duration_difference_seconds"], 10)
        self.assertTrue(match["confident"])

    def test_different_album_and_duration_is_not_confident(self):
        candidate = {"trackName": "Faixa de Teste", "artistName": "Artista", "albumName": "Outro Álbum", "duration": 210}
        match = lyrics.score(candidate, "Faixa de Teste", "Artista", "Álbum", 200, 3)
        self.assertFalse(match["album_match"])
        self.assertFalse(match["confident"])

    def test_missing_duration_and_album_stays_uncertain(self):
        candidate = {"trackName": "Faixa de Teste", "artistName": "Artista"}
        match = lyrics.score(candidate, "Faixa de Teste", "Artista", None, None, 3)
        self.assertFalse(match["confident"])

    def test_different_title_is_not_confident(self):
        candidate = {"trackName": "Outra Faixa", "artistName": "Artista", "duration": 200}
        match = lyrics.score(candidate, "Faixa de Teste", "Artista", None, 200, 3)
        self.assertFalse(match["confident"])

    def test_lrc_timestamps(self):
        lines = lyrics.parse_lrc("[00:01.50]primeira\n[01:02.00]segunda\nsem tempo\n")
        self.assertEqual(lines, [
            {"time_ms": 1500, "text": "primeira"},
            {"time_ms": 62000, "text": "segunda"},
        ])

    def test_normalization_ignores_accents_and_feature_suffix(self):
        self.assertEqual(lyrics.normalize("Canção (feat. Alguém)"), "cancao")


class MprisTests(unittest.TestCase):
    def test_short_name_removes_mpris_prefix(self):
        self.assertEqual(mpris.short_name("org.mpris.MediaPlayer2.spotify"), "spotify")


class MediaCommandTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_spotify_status_does_not_expose_tokens(self):
        code, payload = run_json("media", "spotify", "status", env=self.env)
        self.assertEqual(code, 0)
        text = str(payload)
        self.assertNotIn("access_token\": \"", text)
        self.assertIn("client_id_configured", payload["data"])
        self.assertFalse(payload["data"]["client_id_configured"])

    def cache_lyrics(self, title, artist, album, duration, result):
        cache = self.environment.home / ".cache" / "rice" / "media" / "lyrics"
        cache.mkdir(parents=True, exist_ok=True)
        key = lyrics.cache_key(title, artist, album, duration)
        (cache / f"{key}.json").write_text(json.dumps(result), encoding="utf-8")

    def test_found_lyrics_are_displayed_as_text(self):
        title, artist, album, duration = "Faixa de Teste", "Artista", "Álbum", 200
        self.cache_lyrics(title, artist, album, duration, {
            "provider": "lrclib",
            "found": True,
            "track": title,
            "artist": artist,
            "album": album,
            "instrumental": False,
            "plain": "primeira linha de teste\nsegunda linha de teste",
            "synced": "[00:01.50]primeira linha de teste\n[00:05.00]segunda linha de teste",
        })
        completed = run_rice(
            "media", "lyrics", "--title", title, "--artist", artist,
            "--album", album, "--duration", str(duration), env=self.env,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertNotIn("name 'ctx' is not defined", completed.stdout + completed.stderr)
        self.assertIn("primeira linha de teste", completed.stdout)
        self.assertIn("segunda linha de teste", completed.stdout)

    def test_found_lyrics_are_returned_as_json(self):
        title, artist, album, duration = "Faixa de Teste", "Artista", "Álbum", 200
        self.cache_lyrics(title, artist, album, duration, {
            "provider": "lrclib",
            "found": True,
            "track": title,
            "artist": artist,
            "album": album,
            "instrumental": False,
            "plain": "primeira linha de teste",
            "synced": "[00:01.50]primeira linha de teste",
        })
        code, payload = run_json(
            "media", "lyrics", "--title", title, "--artist", artist,
            "--album", album, "--duration", str(duration), env=self.env,
        )
        self.assertEqual(code, 0, payload)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["plain"], "primeira linha de teste")

    def test_synced_lyrics_are_displayed(self):
        title, artist, album, duration = "Faixa de Teste", "Artista", "Álbum", 200
        self.cache_lyrics(title, artist, album, duration, {
            "provider": "lrclib",
            "found": True,
            "track": title,
            "artist": artist,
            "album": album,
            "instrumental": False,
            "plain": "primeira linha de teste",
            "synced": "[00:01.50]primeira linha de teste",
        })
        completed = run_rice(
            "media", "lyrics", "--sync", "--title", title, "--artist", artist,
            "--album", album, "--duration", str(duration), env=self.env,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("[00:01.500] primeira linha de teste", completed.stdout)


if __name__ == "__main__":
    unittest.main()
