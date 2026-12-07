# driftbox/server.py
from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
import webbrowser
from collections import defaultdict
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse, urlsplit

from . import APP_NAME, __version__
from .config import Settings
from .fonts import FONT_PATH, ensure_font
from .network import Candidate, lan_candidates, qr_svg, qr_terminal
from .storage import PREVIEWABLE, Storage, content_type, kind_of


def _bundle_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "driftbox"
    return Path(__file__).resolve().parent


WEB_DIR = _bundle_dir() / "web"
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/assets/style.css": ("style.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
COOKIE = "driftbox_session"
CHUNK = 1024 * 1024
DIM, BOLD, RESET = "\x1b[2m", "\x1b[1m", "\x1b[0m"

_PIN_MAX_ATTEMPTS = 8
_PIN_WINDOW = 45
_pin_fails: dict[str, list[float]] = defaultdict(list)
_pin_lock = threading.Lock()


def _print_log(ip: str, message: str) -> None:
    if sys.stdout:
        print(f"  {DIM}{time.strftime('%H:%M:%S')}  {ip:<15}{RESET}  {message}", flush=True)


class DriftServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"
    request_queue_size = 64

    def __init__(self, address, settings: Settings, storage: Storage):
        super().__init__(address, Handler)
        self.settings = settings
        self.storage = storage
        self.token = secrets.token_urlsafe(24)
        self.on_log = _print_log

    def addresses(self) -> tuple[str, list[tuple[str, str, str]]]:
        port = self.server_address[1]
        local = f"http://localhost:{port}"
        host = self.settings.host
        if host in ("127.0.0.1", "localhost", "::1"):
            return local, []
        if self.settings.ip:
            found = [Candidate(self.settings.ip, "manual")]
        elif host not in ("0.0.0.0", ""):
            found = [Candidate(host, "bound")]
        else:
            found = lan_candidates()
        return local, [(c.ip, c.name, f"http://{c.ip}:{port}") for c in found]

    def public_url(self) -> str:
        local, network = self.addresses()
        return network[0][2] if network else local


class Handler(BaseHTTPRequestHandler):
    server_version = f"{APP_NAME}/{__version__}"
    timeout = 120

    def log_message(self, *args):
        pass

    def _log(self, message: str) -> None:
        self.server.on_log(self.client_address[0], message)

    def _send(self, status: int, body: bytes = b"", ctype: str = "application/json",
              headers: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if "Cache-Control" not in (headers or {}):
            self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _json(self, status: int, data, headers: dict | None = None):
        self._send(status, json.dumps(data).encode(), headers=headers)

    def _error(self, status: int, message: str):
        self._json(status, {"error": message})

    def _authed(self) -> bool:
        if not self.server.settings.pin:
            return True
        morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        return bool(morsel) and hmac.compare_digest(morsel.value, self.server.token)

    def _body_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 4096:
            return {}
        try:
            return json.loads(self.rfile.read(length))
        except ValueError:
            return {}

    def _share_url(self) -> str:
        host = self.headers.get("Host", "")
        if re.fullmatch(r"[A-Za-z0-9.\-]+(:\d+)?", host) and host.split(":")[0] not in ("localhost", "127.0.0.1"):
            return f"http://{host}"
        return self.server.public_url()

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin") or self.headers.get("Referer", "")
        if not origin:
            return True
        try:
            origin_host = (urlparse(origin).hostname or "").lower()
        except Exception:
            return False
        if not origin_host:
            return False
        host = self.headers.get("Host", "").split(":")[0].lower()
        return origin_host in {host, "localhost", "127.0.0.1", "::1"}

    def _pin_allowed(self) -> bool:
        ip = self.client_address[0]
        now = time.time()
        with _pin_lock:
            recent = [t for t in _pin_fails[ip] if now - t < _PIN_WINDOW]
            _pin_fails[ip] = recent
            return len(recent) < _PIN_MAX_ATTEMPTS

    def _pin_failed(self) -> None:
        with _pin_lock:
            _pin_fails[self.client_address[0]].append(time.time())

    def _pin_success(self) -> None:
        with _pin_lock:
            _pin_fails.pop(self.client_address[0], None)

    def do_GET(self):
        self._route("GET")

    def do_HEAD(self):
        self._route("HEAD")

    def do_POST(self):
        self._route("POST")

    def do_DELETE(self):
        self._route("DELETE")

    def _route(self, method: str):
        url = urlsplit(self.path)
        path, query = url.path, parse_qs(url.query)
        try:
            if method in ("GET", "HEAD") and path in PAGES:
                name, ctype = PAGES[path]
                data = b"" if method == "HEAD" else (WEB_DIR / name).read_bytes()
                return self._send(200, data, ctype)

            if method in ("GET", "HEAD") and path.startswith("/assets/fonts/") and path.endswith(".woff2"):
                font = WEB_DIR / "fonts" / path.rsplit("/", 1)[1]
                if font.is_file():
                    data = b"" if method == "HEAD" else font.read_bytes()
                    return self._send(200, data, "font/woff2",
                                      {"Cache-Control": "public, max-age=31536000, immutable"})
                return self._error(404, "Font not found.")

            if method == "GET" and path == "/api/session":
                return self._json(200, {
                    "pinRequired": bool(self.server.settings.pin),
                    "authenticated": self._authed(),
                })

            if method == "POST" and path == "/api/login":
                return self._login()

            if not self._authed():
                return self._error(401, "PIN required.")

            if method in ("POST", "DELETE") and not self._origin_ok():
                return self._error(403, "Origin not allowed.")

            storage: Storage = self.server.storage

            if method == "GET" and path == "/api/info":
                _, network = self.server.addresses()
                share = self._share_url()
                return self._json(200, {
                    "name": APP_NAME,
                    "version": __version__,
                    "url": share,
                    "qr": qr_svg(share),
                    "addresses": [
                        {"ip": ip, "name": n, "url": u, "qr": qr_svg(u)}
                        for ip, n, u in network
                    ],
                    "maxUploadBytes": self.server.settings.max_upload_bytes,
                })

            if method == "GET" and path == "/api/files":
                items = storage.list()
                return self._json(200, {"files": items, "stats": storage.stats(items)})

            if method == "POST" and path == "/api/upload":
                return self._upload(query)

            if method in ("GET", "HEAD") and path.startswith("/files/"):
                return self._download(unquote(path[7:]), "dl" in query, head=(method == "HEAD"))

            if method == "DELETE" and path.startswith("/api/files/"):
                name = unquote(path[11:])
                if not storage.delete(name):
                    return self._error(404, "File not found.")
                self._log(f"deleted    {name}")
                return self._json(200, {"ok": True})

            self._error(404, "Not found.")

        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.close_connection = True
        except Exception as exc:
            self._log(f"error      {exc!r}")
            try:
                self._error(500, "Something went wrong on the server.")
            except OSError:
                pass

    def _login(self):
        if not self._pin_allowed():
            time.sleep(1.2)
            return self._error(429, "Too many attempts. Try again in a moment.")

        pin = str(self._body_json().get("pin", ""))
        expected = (self.server.settings.pin or "").encode()

        if not hmac.compare_digest(pin.encode(), expected):
            self._pin_failed()
            with _pin_lock:
                n = len(_pin_fails.get(self.client_address[0], []))
            time.sleep(min(1.0 + n * 0.35, 4.0))
            return self._error(403, "Wrong PIN. Try again.")

        self._pin_success()
        cookie = f"{COOKIE}={self.server.token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400"
        self._json(200, {"ok": True}, headers={"Set-Cookie": cookie})

    def _upload(self, query: dict):
        raw_name = (query.get("name") or [""])[0]
        length = self.headers.get("Content-Length", "")
        limit = self.server.settings.max_upload_bytes

        if not raw_name:
            return self._error(400, "Missing file name.")
        if not length.isdigit():
            return self._error(411, "Content-Length is required.")
        if int(length) > limit:
            self.close_connection = True
            return self._error(413, f"File is larger than {limit // 1024 // 1024} MB.")

        name = self.server.storage.save_stream(raw_name, self.rfile, int(length))
        self._log(f"uploaded   {name}  ({int(length) / 1048576:.1f} MB)")
        self._json(201, {"name": name, "size": int(length)})

    def _download(self, name: str, force_download: bool, head: bool = False):
        path = self.server.storage.resolve(name)
        if not path:
            return self._error(404, "File not found.")

        st = path.stat()
        size = st.st_size
        etag = f'"{st.st_mtime_ns:x}-{size:x}"'
        range_header = self.headers.get("Range") if not head else None

        if not range_header and self.headers.get("If-None-Match") == etag:
            return self._send(304, headers={"ETag": etag})

        try:
            span = parse_range(range_header, size)
        except ValueError:
            return self._send(416, headers={"Content-Range": f"bytes */{size}"})

        start, end = span or (0, size - 1)
        length = max(end - start + 1, 0)

        kind = kind_of(name)
        inline = kind in PREVIEWABLE and not force_download
        ctype = content_type(name)
        ascii_name = name.encode("ascii", "replace").decode().replace('"', "'").replace("?", "_")

        headers = {
            "Content-Disposition": (
                f"{'inline' if inline else 'attachment'}; "
                f"filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"
            ),
            "Accept-Ranges": "bytes",
            "ETag": etag,
            "Cache-Control": "no-cache",
            "Last-Modified": time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(st.st_mtime)),
        }
        if ctype != "application/pdf":
            headers["Content-Security-Policy"] = "sandbox"
        if span:
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"

        self.send_response(206 if span else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()

        if head:
            return

        if force_download and not span:
            self._log(f"download   {name}")

        with open(path, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(CHUNK, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    if not header or not header.startswith("bytes="):
        return None
    first, _, last = header[6:].split(",")[0].strip().partition("-")
    try:
        if first == "":
            n = int(last)
            start, end = max(size - n, 0), size - 1
        else:
            start = int(first)
            end = min(int(last) if last else size - 1, size - 1)
    except ValueError:
        return None
    if start > end or start >= size:
        raise ValueError("unsatisfiable range")
    return start, end


def _prepare_console() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    if os.name == "nt":
        os.system("")


def create_server(settings: Settings) -> DriftServer:
    storage = Storage(settings.storage_dir)
    for port in range(settings.port, settings.port + 10):
        try:
            return DriftServer((settings.host, port), settings, storage)
        except OSError:
            continue
    raise SystemExit(f"Could not open a port between {settings.port} and {settings.port + 9}.")


def serve(settings: Settings) -> None:
    _prepare_console()
    httpd = create_server(settings)

    if not FONT_PATH.exists() and not os.environ.get("DRIFTBOX_OFFLINE"):
        threading.Thread(target=ensure_font, daemon=True).start()

    local, network = httpd.addresses()
    url = httpd.public_url()

    print(f"\n  {BOLD}{APP_NAME}{RESET}  v{__version__}\n")
    print(f"  Local     {local}")
    for i, (ip, name, address) in enumerate(network):
        label = "Network" if i == 0 else "Also"
        print(f"  {label:<9} {address}{f'  {DIM}{name}{RESET}' if name else ''}")
    print(f"  Storage   {settings.storage_dir}")
    print(f"  Access    {'PIN protected' if settings.pin else 'Open to everyone on this network'}")

    qr = qr_terminal(url)
    if qr:
        print(f"\n{qr}\n\n  Scan to open on your phone")
    elif network:
        print("\n  Tip: run  pip install segno  to show a QR code here")
    print("\n  Press Ctrl+C to stop\n")

    if settings.open_browser:
        threading.Timer(0.6, webbrowser.open, args=(local,)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.\n")
    finally:
        httpd.server_close()