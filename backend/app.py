"""Local BleepOff Spotify PKCE proof of concept.

Run from the repository root:
    python -m pip install -r backend/requirements.txt
    python backend/app.py

Then open http://127.0.0.1:8888 and connect Spotify.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import secrets
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from matching import find_explicit_candidates
from storage import save_replacement, list_replacements, delete_replacement, find_replacement

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback")
SCOPES = os.getenv("SPOTIFY_SCOPES", "user-read-currently-playing")
AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
CURRENTLY_PLAYING_URL = "https://api.spotify.com/v1/me/player/currently-playing"
PORT = int(os.getenv("PORT", "8888"))
HOST = os.getenv("HOST", "127.0.0.1")
ACCESS_CODE = os.getenv("BLEEPOFF_ACCESS_CODE", "")

def load_env() -> None:
    global CLIENT_ID, REDIRECT_URI, SCOPES
    if not ENV_FILE.exists():
        return
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", CLIENT_ID)
    REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", REDIRECT_URI)
    SCOPES = os.getenv("SPOTIFY_SCOPES", SCOPES)

def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def request_json(url: str, data: dict[str, str] | None = None,
                 headers: dict[str, str] | None = None) -> tuple[int, Any]:
    payload = urllib.parse.urlencode(data).encode() if data is not None else None
    req = Request(url, data=payload, headers=headers or {})
    try:
        with urlopen(req, timeout=20) as response:
            body = response.read()
            return response.status, json.loads(body) if body else {}
    except HTTPError as exc:
        body = exc.read()
        try:
            parsed = json.loads(body) if body else {}
        except json.JSONDecodeError:
            parsed = {"error": body.decode("utf-8", "replace")}
        return exc.code, parsed

class State:
    verifier = ""
    state = ""
    access_token = ""
    refresh_token = ""
    expires_at = 0.0
    lock = threading.Lock()

STATE = State()

def page(title: str, body: str) -> bytes:
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#111111">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest.webmanifest">
<title>{html.escape(title)}</title>
<style>
*{{box-sizing:border-box}}
body{{font:16px system-ui;max-width:680px;margin:0 auto;padding:24px 16px;min-height:100vh;background:#111;color:#eee;display:flex;align-items:center}}
.card{{width:100%;background:#202020;padding:24px;border-radius:20px;overflow-wrap:anywhere}}
h1{{font-size:clamp(28px,8vw,40px);margin-top:0}} h2{{line-height:1.25}}
a,button{{display:inline-block;color:#111;background:#1ed760;padding:13px 18px;border:0;border-radius:24px;font-weight:700;text-decoration:none;cursor:pointer;margin:6px 4px 6px 0}}
button{{font:inherit;font-weight:700}} p,li{{line-height:1.5}} li{{margin:18px 0}}
small{{color:#aaa}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}
@media(max-width:420px){{body{{padding:12px}}.card{{padding:18px}}a,button{{padding:12px 15px}}}}
</style>
<div class="card"><h1>BleepOff</h1>{body}</div>
<script>if("serviceWorker" in navigator && location.protocol === "https:"){{navigator.serviceWorker.register("/sw.js").catch(()=>{{}});}}</script>
</html>""".encode()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_: Any) -> None:
        pass

    def authorized(self) -> bool:
        if not ACCESS_CODE:
            return True
        header = self.headers.get("Authorization", "")
        try:
            decoded = base64.b64decode(header.split(" ", 1)[1]).decode("utf-8") if header.startswith("Basic ") else ""
            _, supplied = decoded.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            supplied = ""
        if secrets.compare_digest(supplied, ACCESS_CODE):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="BleepOff"')
        self.end_headers()
        return False

    def send_page(self, title: str, body: str, status: int = 200) -> None:
        content = page(title, body)
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        if not self.authorized():
            return
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/manifest.webmanifest":
            data = b'{"name":"BleepOff","short_name":"BleepOff","start_url":"/","display":"standalone","background_color":"#111111","theme_color":"#111111"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/manifest+json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/sw.js":
            data = b'const CACHE="bleepoff-shell-v1"; self.addEventListener("install",e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(["/"])))); self.addEventListener("fetch",e=>{if(e.request.method==="GET" && new URL(e.request.url).origin===location.origin)e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)));});'
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/":
            if not CLIENT_ID:
                self.send_page("Setup needed", "<h2>Spotify Client ID is missing</h2><p>Add it to the project root .env file. See .env.example.</p>")
                return
            self.send_page("Connect Spotify", '<p>Connect your Spotify account to read the track currently playing.</p><p><a href="/login">Connect Spotify</a></p><p><a href="/auto">Check saved replacement</a></p><p><a href="/library">My replacements</a></p><small>Permission requested: currently playing track only.</small>')
            return
        if parsed.path == "/login":
            self.start_login()
            return
        if parsed.path == "/callback":
            self.handle_callback(urllib.parse.parse_qs(parsed.query))
            return
        if parsed.path == "/current":
            self.show_current_track()
            return
        if parsed.path == "/auto":
            self.show_auto_replacement()
            return
        if parsed.path == "/matches":
            self.show_explicit_matches()
            return
        if parsed.path == "/library":
            self.show_library()
            return
        if parsed.path == "/logout":
            with STATE.lock:
                STATE.access_token = STATE.refresh_token = ""
                STATE.expires_at = 0
            self.send_page("Disconnected", '<p>Local Spotify session cleared.</p><p><a href="/">Back</a></p>')
            return
        self.send_page("Not found", "<p>Not found.</p>", 404)

    def do_POST(self) -> None:
        if not self.authorized():
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length > 16384:
            self.send_page("Request too large", "<p>Request rejected.</p>", 413)
            return
        form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8"))
        values = {key: items[0] for key, items in form.items() if items}
        if self.path == "/save":
            required = ["source_id", "source_name", "source_artists", "replacement_id",
                        "replacement_name", "replacement_artists", "replacement_url"]
            if any(not values.get(key) for key in required):
                self.send_page("Cannot save", "<p>Some track details are missing.</p><p><a href='/matches'>Back</a></p>", 400)
                return
            try:
                score = float(values.get("score", "0"))
                if not 0 <= score <= 1:
                    raise ValueError("Invalid match score")
                save_replacement(
                    {"id": values["source_id"], "name": values["source_name"], "artists": values["source_artists"]},
                    {"id": values["replacement_id"], "name": values["replacement_name"],
                     "artists": values["replacement_artists"], "url": values["replacement_url"], "score": score}
                )
            except (ValueError, KeyError) as exc:
                self.send_page("Cannot save", f"<p>{html.escape(str(exc))}</p>", 400)
                return
            self.send_response(303)
            self.send_header("Location", "/library")
            self.end_headers()
            return
        if self.path == "/delete":
            source_id = values.get("source_id", "")
            if source_id:
                delete_replacement(source_id)
            self.send_response(303)
            self.send_header("Location", "/library")
            self.end_headers()
            return
        self.send_page("Not found", "<p>Not found.</p>", 404)

    def show_library(self) -> None:
        entries = list_replacements()
        if not entries:
            body = "<p>Your personal replacement library is empty.</p>"
        else:
            cards = []
            for entry in entries:
                link = html.escape(entry["replacement_url"], quote=True)
                source = html.escape(entry["source_name"])
                source_artist = html.escape(entry["source_artists"])
                replacement = html.escape(entry["replacement_name"])
                replacement_artist = html.escape(entry["replacement_artists"])
                source_id = html.escape(entry["source_id"], quote=True)
                cards.append(
                    f"<li><b>{source}</b> — {source_artist}<br>→ <b>{replacement}</b> — {replacement_artist}"
                    f"<br><a href='{link}' target='_blank' rel='noopener'>Open replacement in Spotify</a>"
                    f"<form method='post' action='/delete'><input type='hidden' name='source_id' value='{source_id}'>"
                    f"<button type='submit'>Remove</button></form></li>"
                )
            body = "<ol>" + "".join(cards) + "</ol>"
        self.send_page("My replacements", body + "<p><a href='/matches'>Find another</a> · <a href='/'>Home</a></p>")

    def start_login(self) -> None:
        verifier = b64url(secrets.token_bytes(64))
        challenge = b64url(hashlib.sha256(verifier.encode()).digest())
        state = secrets.token_urlsafe(24)
        with STATE.lock:
            STATE.verifier, STATE.state = verifier, state
        params = {
            "client_id": CLIENT_ID,
            "response_type": "code",
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
        }
        self.send_response(302)
        self.send_header("Location", AUTHORIZE_URL + "?" + urllib.parse.urlencode(params))
        self.end_headers()

    def handle_callback(self, query: dict[str, list[str]]) -> None:
        error = query.get("error", [""])[0]
        if error:
            self.send_page("Spotify authorization failed", f"<p>{html.escape(error)}</p><p><a href='/'>Try again</a></p>", 400)
            return
        code = query.get("code", [""])[0]
        returned_state = query.get("state", [""])[0]
        with STATE.lock:
            verifier, expected_state = STATE.verifier, STATE.state
        if not code or not secrets.compare_digest(returned_state, expected_state):
            self.send_page("Authorization error", "<p>Missing code or invalid state. Please try again.</p><p><a href='/'>Back</a></p>", 400)
            return
        status, result = request_json(TOKEN_URL, {
            "client_id": CLIENT_ID,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
            "code_verifier": verifier,
        }, {"Content-Type": "application/x-www-form-urlencoded"})
        if status != 200:
            self.send_page("Token exchange failed", f"<pre>{html.escape(json.dumps(result, indent=2))}</pre><p><a href='/'>Try again</a></p>", 502)
            return
        with STATE.lock:
            STATE.access_token = result.get("access_token", "")
            STATE.refresh_token = result.get("refresh_token", "")
            STATE.expires_at = time.time() + int(result.get("expires_in", 3600)) - 30
        self.send_page("Spotify connected", "<p>Authorization successful.</p><p><a href='/current'>Show currently playing track</a> · <a href='/matches'>Find explicit version</a></p>")

    def get_access_token(self) -> str:
        with STATE.lock:
            if STATE.access_token and time.time() < STATE.expires_at:
                return STATE.access_token
            refresh = STATE.refresh_token
        if not refresh:
            return ""
        status, result = request_json(TOKEN_URL, {
            "client_id": CLIENT_ID,
            "grant_type": "refresh_token",
            "refresh_token": refresh,
        }, {"Content-Type": "application/x-www-form-urlencoded"})
        if status != 200:
            return ""
        with STATE.lock:
            STATE.access_token = result.get("access_token", "")
            STATE.expires_at = time.time() + int(result.get("expires_in", 3600)) - 30
            if result.get("refresh_token"):
                STATE.refresh_token = result["refresh_token"]
            return STATE.access_token

    def show_explicit_matches(self) -> None:
        token = self.get_access_token()
        if not token:
            self.send_page("Connect Spotify", "<p>Your session is missing or expired.</p><p><a href='/'>Connect Spotify</a></p>")
            return
        status, result = request_json(CURRENTLY_PLAYING_URL, headers={"Authorization": f"Bearer {token}"})
        if status == 204:
            self.send_page("Nothing playing", "<p>Start a track in Spotify, then try again.</p><p><a href='/matches'>Retry</a></p>")
            return
        if status != 200:
            self.send_page("Spotify API error", f"<p>HTTP {status}</p><pre>{html.escape(json.dumps(result, indent=2))}</pre>", 502)
            return
        item = result.get("item") or {}
        try:
            candidates = find_explicit_candidates(item, token)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            self.send_page("Spotify search error", f"<p>Spotify returned HTTP {exc.code}.</p><pre>{html.escape(detail)}</pre><p><a href='/current'>Back</a></p>", 502)
            return
        except (URLError, TimeoutError, ValueError) as exc:
            self.send_page("Search failed", f"<p>{html.escape(str(exc))}</p><p><a href='/matches'>Try again</a></p>", 502)
            return
        title = html.escape(item.get("name", "Unknown track"))
        artist = html.escape(", ".join(a.get("name", "") for a in item.get("artists", [])))
        if not candidates:
            body = f"<h2>Playing: {title}</h2><p>{artist}</p><p>No close explicit match found. This does not prove that none exists.</p>"
        else:
            rows = []
            for candidate in candidates:
                href = html.escape(candidate.get("url", ""), quote=True)
                source_artists = ", ".join(a.get("name", "") for a in item.get("artists", []))
                form_values = {
                    "source_id": item.get("id", ""),
                    "source_name": item.get("name", ""),
                    "source_artists": source_artists,
                    "replacement_id": candidate.get("id", ""),
                    "replacement_name": candidate.get("name", ""),
                    "replacement_artists": candidate.get("artists", ""),
                    "replacement_url": candidate.get("url", ""),
                    "score": str(candidate.get("score", 0)),
                }
                hidden = "".join(
                    f'<input type="hidden" name="{html.escape(key, quote=True)}" value="{html.escape(str(value), quote=True)}">'
                    for key, value in form_values.items()
                )
                rows.append(
                    "<li><b>" + html.escape(candidate["name"]) + "</b><br>"
                    + html.escape(candidate["artists"]) + "<br><small>"
                    + html.escape(candidate["album"]) + " · match "
                    + str(round(candidate["score"] * 100)) + "%</small><br>"
                    + (f'<a href="{href}" target="_blank" rel="noopener">Open explicit version in Spotify</a>' if href else "")
                    + f"<form method='post' action='/save'>{hidden}<button type='submit'>Save replacement</button></form></li>"
                )
            body = f"<h2>Playing: {title}</h2><p>{artist}</p><h3>Possible explicit versions</h3><ol>" + "".join(rows) + "</ol>"
        self.send_page("Explicit matches", body + "<p><a href='/library'>My replacements</a> · <a href='/matches'>Search again</a> · <a href='/current'>Back</a></p>")


    def show_auto_replacement(self) -> None:
        token = self.get_access_token()
        if not token:
            self.send_page("Connect Spotify", "<p>Your session is missing or expired.</p><p><a href='/'>Connect Spotify</a></p>")
            return
        status, result = request_json(
            CURRENTLY_PLAYING_URL,
            headers={"Authorization": f"Bearer {token}"}
        )
        if status == 204:
            self.send_page("Nothing playing", "<p>Start a track in Spotify, then try again.</p><p><a href='/auto'>Retry</a></p>")
            return
        if status != 200:
            self.send_page("Spotify API error", f"<p>HTTP {status}</p><pre>{html.escape(json.dumps(result, indent=2))}</pre>", 502)
            return
        item = result.get("item") or {}
        saved = find_replacement(item.get("id", ""))
        title = html.escape(item.get("name", "Unknown track"))
        artists = html.escape(", ".join(a.get("name", "") for a in item.get("artists", [])))
        if saved:
            replacement = html.escape(saved["replacement_name"])
            replacement_artists = html.escape(saved["replacement_artists"])
            link = html.escape(saved["replacement_url"], quote=True)
            body = (
                f"<h2>Saved replacement found</h2><p>Playing: <b>{title}</b> — {artists}</p>"
                f"<p>Explicit version: <b>{replacement}</b> — {replacement_artists}</p>"
                f"<p><a href='{link}' target='_blank' rel='noopener'>Open explicit version in Spotify</a></p>"
            )
        else:
            body = (
                f"<h2>No saved replacement yet</h2><p>Playing: <b>{title}</b> — {artists}</p>"
                "<p>Find a possible explicit version and save it to your library.</p>"
                "<p><a href='/matches'>Find explicit version</a></p>"
            )
        self.send_page("Automatic replacement check", body + "<p><a href='/auto'>Check again</a> · <a href='/library'>My replacements</a> · <a href='/'>Home</a></p>")

    def show_current_track(self) -> None:
        token = self.get_access_token()
        if not token:
            self.send_page("Connect Spotify", "<p>Your session is missing or expired.</p><p><a href='/'>Connect Spotify</a></p>")
            return
        status, result = request_json(CURRENTLY_PLAYING_URL, headers={"Authorization": f"Bearer {token}"})
        if status == 204:
            self.send_page("Nothing playing", "<p>Spotify is not currently playing a track.</p><p><a href='/current'>Refresh</a> · <a href='/logout'>Disconnect</a></p>")
            return
        if status != 200:
            self.send_page("Spotify API error", f"<p>HTTP {status}</p><pre>{html.escape(json.dumps(result, indent=2))}</pre><p><a href='/'>Home</a></p>", status if status < 500 else 502)
            return
        item = result.get("item") or {}
        artists = ", ".join(a.get("name", "") for a in item.get("artists", []))
        name = item.get("name", "Unknown track")
        album = (item.get("album") or {}).get("name", "")
        link = ((item.get("external_urls") or {}).get("spotify", ""))
        link_html = f'<p><a href="{html.escape(link, quote=True)}" target="_blank" rel="noopener">Open in Spotify</a></p>' if link else ""
        self.send_page("Currently playing", f"<h2>{html.escape(name)}</h2><p>{html.escape(artists)}</p><small>{html.escape(album)}</small>{link_html}<p><a href='/auto'>Check saved replacement</a> · <a href='/current'>Refresh</a> · <a href='/logout'>Disconnect</a></p>")

def main() -> None:
    load_env()
    if not CLIENT_ID:
        print("Missing SPOTIFY_CLIENT_ID. Create a .env file in the project root; see .env.example.")
    server = HTTPServer((HOST, PORT), Handler)
    print(f"BleepOff running at http://127.0.0.1:{PORT}")
    threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping BleepOff.")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
