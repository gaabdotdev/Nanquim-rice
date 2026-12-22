"""Integração opcional com a Spotify Web API usando OAuth Authorization Code com PKCE.

Os tokens ficam no Secret Service (org.freedesktop.secrets), fornecido neste
sistema pelo gnome-keyring. Nenhum token é gravado em arquivo ou exibido.
Não há Client Secret.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API_URL = "https://api.spotify.com/v1"
ATTRIBUTES = {"application": "rice", "service": "spotify"}


class SpotifyError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, retry_after: str | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _collection():
    try:
        import secretstorage
    except ImportError as exc:
        raise SpotifyError("python3-secretstorage não está disponível; os tokens não serão armazenados") from exc
    try:
        connection = secretstorage.dbus_init()
        collection = secretstorage.get_default_collection(connection)
        if collection.is_locked():
            raise SpotifyError("o chaveiro do Secret Service está bloqueado")
        return collection
    except SpotifyError:
        raise
    except Exception as exc:
        raise SpotifyError(f"Secret Service indisponível: {exc}") from exc


def load_tokens() -> dict | None:
    collection = _collection()
    for item in collection.search_items(ATTRIBUTES):
        try:
            return json.loads(item.get_secret().decode())
        except (ValueError, UnicodeDecodeError):
            return None
    return None


def save_tokens(tokens: dict) -> None:
    collection = _collection()
    collection.create_item("RICE Spotify OAuth", ATTRIBUTES, json.dumps(tokens).encode(), replace=True)


def delete_tokens() -> bool:
    collection = _collection()
    removed = False
    for item in collection.search_items(ATTRIBUTES):
        item.delete()
        removed = True
    return removed


def secret_service_available() -> tuple[bool, str]:
    try:
        _collection()
        return True, "disponível"
    except SpotifyError as exc:
        return False, str(exc)


def _post_form(url: str, data: dict) -> dict:
    body = urllib.parse.urlencode(data).encode()
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        raise SpotifyError(f"falha de autenticação: HTTP {exc.code}", status=exc.code) from exc
    except urllib.error.URLError as exc:
        raise SpotifyError(f"falha de rede na autenticação: {exc.reason}") from exc


def authorize(client_id: str, redirect_uri: str, scopes: list[str], *, open_browser: bool = True, timeout: float = 180) -> dict:
    parsed = urllib.parse.urlparse(redirect_uri)
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise SpotifyError("o redirecionamento precisa usar 127.0.0.1 ou localhost")
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(64)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": " ".join(scopes),
        "state": state,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
    received: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            received.update({key: values[0] for key, values in query.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Autorização recebida. Você pode fechar esta janela.".encode())

        def log_message(self, *_args):
            return

    port = parsed.port or 80
    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    server.timeout = timeout
    print("Abra este endereço para autorizar o RICE no Spotify:")
    print(url)
    if open_browser:
        webbrowser.open(url)
    deadline = time.monotonic() + timeout
    while "code" not in received and "error" not in received and time.monotonic() < deadline:
        server.handle_request()
    server.server_close()
    if received.get("error"):
        raise SpotifyError(f"autorização recusada: {received['error']}")
    if received.get("state") != state:
        raise SpotifyError("estado OAuth inválido; autorização descartada")
    if "code" not in received:
        raise SpotifyError("tempo esgotado aguardando a autorização")
    tokens = _post_form(TOKEN_URL, {
        "grant_type": "authorization_code",
        "code": received["code"],
        "redirect_uri": redirect_uri,
        "client_id": client_id,
        "code_verifier": verifier,
    })
    tokens["expires_at"] = time.time() + int(tokens.get("expires_in", 3600)) - 60
    tokens["client_id"] = client_id
    save_tokens(tokens)
    return {"scope": tokens.get("scope"), "expires_in": tokens.get("expires_in")}


def access_token() -> tuple[str, dict]:
    tokens = load_tokens()
    if not tokens:
        raise SpotifyError("Spotify não autorizado. Execute rice media spotify login.", status=401)
    if time.time() >= float(tokens.get("expires_at", 0)):
        refresh = tokens.get("refresh_token")
        if not refresh:
            raise SpotifyError("token expirado e sem refresh token; autorize novamente", status=401)
        refreshed = _post_form(TOKEN_URL, {
            "grant_type": "refresh_token",
            "refresh_token": refresh,
            "client_id": tokens.get("client_id", ""),
        })
        tokens["access_token"] = refreshed["access_token"]
        if refreshed.get("refresh_token"):
            tokens["refresh_token"] = refreshed["refresh_token"]
        tokens["expires_at"] = time.time() + int(refreshed.get("expires_in", 3600)) - 60
        save_tokens(tokens)
    return tokens["access_token"], tokens


def api(path: str, method: str = "GET", query: dict | None = None):
    token, _tokens = access_token()
    url = API_URL + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    request = urllib.request.Request(url, method=method, headers={"Authorization": f"Bearer {token}"})
    if method in {"PUT", "POST"}:
        request.data = b""
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            if response.status == 204:
                return None
            body = response.read()
            return json.loads(body.decode()) if body else None
    except urllib.error.HTTPError as exc:
        retry = exc.headers.get("Retry-After") if exc.headers else None
        messages = {
            401: "token inválido ou expirado",
            403: "a conta ou o aplicativo não tem permissão para esta operação; o controle de reprodução exige Spotify Premium",
            404: "dispositivo indisponível ou recurso não encontrado",
            429: f"limite de requisições atingido; tente novamente após {retry or '?'} s",
        }
        raise SpotifyError(messages.get(exc.code, f"Spotify respondeu HTTP {exc.code}"), status=exc.code, retry_after=retry) from exc
    except urllib.error.URLError as exc:
        raise SpotifyError(f"falha de rede: {exc.reason}") from exc


def currently_playing() -> dict:
    data = api("/me/player/currently-playing")
    if data is None:
        return {"playing": False, "status": 204, "message": "nada em reprodução"}
    item = data.get("item") or {}
    images = ((item.get("album") or {}).get("images") or [])
    return {
        "playing": bool(data.get("is_playing")),
        "track": item.get("name"),
        "artist": ", ".join(a.get("name", "") for a in item.get("artists") or []) or None,
        "album": (item.get("album") or {}).get("name"),
        "duration_ms": item.get("duration_ms"),
        "position_ms": data.get("progress_ms"),
        "url": (item.get("external_urls") or {}).get("spotify"),
        "artwork_url": images[0]["url"] if images else None,
        "device": (data.get("device") or {}).get("name"),
        "type": data.get("currently_playing_type"),
    }
