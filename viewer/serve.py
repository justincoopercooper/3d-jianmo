"""Offline, read-only HTTP server for the viewer. Uses only Python's standard library."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import socket
from urllib.parse import unquote, urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
STATIC = {"index.html": "text/html; charset=utf-8", "viewer.js": "text/javascript; charset=utf-8",
          "style.css": "text/css; charset=utf-8", "roster.json": "application/json; charset=utf-8",
          "mark.svg": "image/svg+xml", "licenses.txt": "text/plain; charset=utf-8"}


class Viewer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond(True)

    def do_HEAD(self):
        self.respond(False)

    def respond(self, send):
        path = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        mime = STATIC.get(path)
        if path.startswith("models/") and path.count("/") == 1:
            mime = {".vrm": "model/gltf-binary", ".png": "image/png", ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(Path(path).suffix.lower())
        if not mime or any(c in path for c in ("\\", ":", "\0")):
            return self.send_error(404)
        item = ROOT / path
        if not item.is_file() or item.resolve() != item:
            return self.send_error(404)
        try:
            with item.open("rb") as stream:
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(os.fstat(stream.fileno()).st_size))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self' blob: data:; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
                self.end_headers()
                if send:
                    shutil.copyfileobj(stream, self.wfile, length=256*1024)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lan", action="store_true", help="Listen on all IPv4 interfaces")
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    loopback = socket.inet_ntoa(socket.INADDR_LOOPBACK.to_bytes(4, "big"))
    host = "" if args.lan else loopback
    try:
        server = ThreadingHTTPServer((host, args.port), Viewer)
    except OSError:
        server = ThreadingHTTPServer((host, 0), Viewer)
    with server:
        port = server.server_port
        url = f"http://{loopback}:{port}/"
        print(f"Studio    {url}", flush=True)
        if args.lan:
            print("LAN access enabled. Only use on trusted networks.")
            for ip in sorted(set(socket.gethostbyname_ex(socket.gethostname())[2])):
                if not ip.startswith("127."):
                    print(f"          http://{ip}:{port}/")
        print("Ctrl+C to stop.", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
