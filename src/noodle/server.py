"""Preview server: a thin HTTP adapter over the core catalog and `save`.

Routes: GET / (the page), GET /static/fonts/<file> (the page's own fonts),
GET /api/fonts, GET /fonts/<id>, POST /api/save, POST /api/cancel.
"""

import dataclasses
import http.server
import json
import threading
import warnings
from importlib import resources
from pathlib import Path

from .catalog import Catalog, Entry
from .errors import NoodleWarning
from .save import save

PAGE_FONTS = ("NoodleSansFlex-Regular.ttf", "NoodleSymbols-Regular.ttf")
FONT_MIME = {b"wOF2": "font/woff2", b"wOFF": "font/woff", b"OTTO": "font/otf"}


def entry_json(entry: Entry) -> dict:
    data = dataclasses.asdict(entry)
    data.pop("path")
    data.pop("subsets")  # members of a group; the page shows the group
    return data


class PreviewServer:
    def __init__(self, catalog: Catalog, dest: Path, format: str):
        self.catalog = catalog
        self.dest = dest
        self.format = format
        self.saved = threading.Event()
        self.saved_paths: list[Path] = []
        self.saved_warnings: list[str] = []
        self.cancelled = False  # set by the page's Cancel button; `saved` is set too
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def _handler(self):
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def _send(self, status, body: bytes, ctype: str):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj, status=200):
                self._send(status, json.dumps(obj).encode(), "application/json")

            def do_GET(self):
                if self.path == "/":
                    page = resources.files("noodle").joinpath("static/index.html").read_bytes()
                    self._send(200, page, "text/html; charset=utf-8")
                elif self.path.startswith("/static/fonts/"):
                    name = self.path.removeprefix("/static/fonts/")
                    if name not in PAGE_FONTS:
                        return self._json({"error": "not found"}, 404)
                    data = resources.files("noodle").joinpath("static/fonts", name).read_bytes()
                    self._send(200, data, "font/ttf")
                elif self.path == "/api/fonts":
                    self._json(
                        {
                            "fonts": [entry_json(e) for e in server.catalog.entries],
                            "format": server.format,
                            "dest": str(server.dest),
                        }
                    )
                elif self.path.startswith("/fonts/"):
                    try:
                        entry = server.catalog.get(self.path.removeprefix("/fonts/"))
                    except StopIteration:
                        return self._json({"error": "unknown font"}, 404)
                    try:
                        data = entry.data  # a subset group previews as one merged face
                    except Exception:
                        data = entry.subsets[0].data if entry.subsets else b""
                    self._send(200, data, FONT_MIME.get(data[:4], "font/ttf"))
                else:
                    self._json({"error": "not found"}, 404)

            def do_POST(self):
                if self.path not in ("/api/save", "/api/cancel"):
                    return self._json({"error": "not found"}, 404)
                if server.saved.is_set():
                    return self._json({"error": "already saved or cancelled"}, 409)
                if self.path == "/api/cancel":
                    server.cancelled = True
                    self._json({"cancelled": True})
                    return server.saved.set()
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                try:
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always", NoodleWarning)
                        paths = save(
                            server.catalog,
                            selection=body.get("selection", []),
                            edits=body.get("edits", {}),
                            format=body.get("format", server.format),
                            dest=server.dest,
                            raw=body.get("raw", []),
                        )
                except Exception as e:
                    return self._json({"error": f"{type(e).__name__}: {e}"}, 500)
                server.saved_paths = paths
                server.saved_warnings = [
                    str(w.message) for w in caught if issubclass(w.category, NoodleWarning)
                ]
                self._json(
                    {"paths": [str(p) for p in paths], "warnings": server.saved_warnings}
                )
                server.saved.set()

        return Handler
