"""Provider de letras baseado no LRCLIB, com cache e avaliação de correspondência."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from rice_core import paths


def cache_dir() -> Path:
    return paths.ensure_private_dir(paths.rice_cache() / "media" / "lyrics")


def normalize(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\((feat|ft|with)\.?[^)]*\)|\[[^\]]*\]", " ", text)
    text = re.sub(r"\s-\s(remaster(ed)?|live|radio edit).*$", " ", text)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def cache_key(title: str, artist: str, album: str | None, duration: int | None) -> str:
    # A versão separa resultados calculados com regras anteriores de correspondência.
    raw = json.dumps(["match-v2", normalize(title), normalize(artist), normalize(album), duration], ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def request_json(url: str, timeout: float, user_agent: str):
    request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def score(candidate: dict, title: str, artist: str, album: str | None, duration: int | None, tolerance: int) -> dict:
    title_match = normalize(candidate.get("trackName") or candidate.get("name")) == normalize(title)
    candidate_artist = normalize(candidate.get("artistName"))
    artist_match = bool(candidate_artist) and (candidate_artist == normalize(artist) or candidate_artist in normalize(artist) or normalize(artist) in candidate_artist)
    album_match = bool(album) and normalize(candidate.get("albumName")) == normalize(album)
    candidate_duration = candidate.get("duration")
    duration_diff = None
    duration_match = None
    if duration and isinstance(candidate_duration, (int, float)):
        duration_diff = abs(float(candidate_duration) - duration)
        duration_match = duration_diff <= tolerance
    # Título e artista precisam coincidir. A duração dentro da tolerância ou o mesmo álbum confirmam a correspondência.
    confirmed = duration_match is True or album_match
    confident = title_match and artist_match and confirmed
    return {
        "title_match": title_match,
        "artist_match": artist_match,
        "album_match": album_match,
        "duration_difference_seconds": duration_diff,
        "confident": confident,
    }


def lookup(title: str, artist: str, album: str | None, duration: int | None, settings: dict) -> dict:
    key = cache_key(title, artist, album, duration)
    cached = cache_dir() / f"{key}.json"
    if cached.is_file():
        try:
            data = json.loads(cached.read_text(encoding="utf-8"))
            data["cached"] = True
            return data
        except (OSError, json.JSONDecodeError):
            cached.unlink(missing_ok=True)

    endpoint = settings.get("endpoint", "https://lrclib.net/api").rstrip("/")
    timeout = float(settings.get("timeout_seconds", 10))
    agent = settings.get("user_agent", "RICE-Media/1.0")
    tolerance = int(settings.get("duration_tolerance_seconds", 3))
    query = {"track_name": title, "artist_name": artist}
    if album:
        query["album_name"] = album
    if duration:
        query["duration"] = str(duration)

    result: dict = {"provider": "lrclib", "found": False, "match": None, "cached": False,
                    "query": {"title": title, "artist": artist, "album": album, "duration_seconds": duration}}
    candidate = None
    try:
        candidate = request_json(f"{endpoint}/get?{urllib.parse.urlencode(query)}", timeout, agent)
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            result["error"] = f"LRCLIB respondeu HTTP {exc.code}"
            return result
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        result["error"] = f"LRCLIB indisponível: {exc}"
        return result

    candidates = [candidate] if isinstance(candidate, dict) else []
    if not candidates:
        search = {"track_name": title, "artist_name": artist}
        try:
            found = request_json(f"{endpoint}/search?{urllib.parse.urlencode(search)}", timeout, agent)
            candidates = found if isinstance(found, list) else []
        except Exception as exc:
            result["error"] = f"busca no LRCLIB falhou: {exc}"
            return result

    evaluated = []
    for item in candidates[:20]:
        evaluated.append((score(item, title, artist, album, duration, tolerance), item))
    confident = [pair for pair in evaluated if pair[0]["confident"]]
    if confident:
        def preference(pair):
            match = pair[0]
            difference = match["duration_difference_seconds"]
            return (
                0 if match["album_match"] else 1,
                difference if difference is not None else float("inf"),
            )

        match, item = min(confident, key=preference)
        result.update({
            "found": True,
            "match": match,
            "id": item.get("id"),
            "track": item.get("trackName"),
            "artist": item.get("artistName"),
            "album": item.get("albumName"),
            "duration_seconds": item.get("duration"),
            "instrumental": bool(item.get("instrumental")),
            "plain": item.get("plainLyrics"),
            "synced": item.get("syncedLyrics"),
        })
    elif evaluated:
        result["uncertain_candidates"] = [
            {"track": item.get("trackName"), "artist": item.get("artistName"), "album": item.get("albumName"),
             "duration_seconds": item.get("duration"), "match": match}
            for match, item in evaluated[:5]
        ]
        result["reason"] = "há resultados, mas nenhum corresponde com segurança à faixa"
    else:
        result["reason"] = "nenhuma letra encontrada"

    if "error" not in result:
        cached.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        cached.chmod(0o600)
    return result


LRC_LINE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")


def parse_lrc(text: str | None) -> list[dict]:
    lines = []
    for raw in (text or "").splitlines():
        stamps = list(LRC_LINE.finditer(raw))
        if not stamps:
            continue
        content = stamps[-1].group(3).strip()
        for stamp in stamps:
            seconds = int(stamp.group(1)) * 60 + float(stamp.group(2))
            lines.append({"time_ms": int(round(seconds * 1000)), "text": content})
    return sorted(lines, key=lambda item: item["time_ms"])


def clear_cache() -> int:
    removed = 0
    for item in cache_dir().glob("*.json"):
        item.unlink()
        removed += 1
    return removed
