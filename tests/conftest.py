"""Shared test fixtures.

`fixture_site` serves a copy of tests/fixtures/site/ from a temp directory,
with tests/fixtures/fonts/ mounted at /fonts/. Add pages to site/ and fonts to
fonts/; reference fonts from pages as "/fonts/<file>".

Extra routes: "/redirect/<path>" answers 302 to "/<path>", and
"/opaque/<file>" serves "/fonts/<file>" as application/octet-stream.
"""

import functools
import http.server
import shutil
import threading
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/redirect/"):
            self.send_response(302)
            self.send_header("Location", self.path.removeprefix("/redirect"))
            self.end_headers()
        elif self.path.startswith("/opaque/"):
            data = (Path(self.directory) / "fonts" / self.path.removeprefix("/opaque/")).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            super().do_GET()

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="session")
def fixture_site(tmp_path_factory):
    """Base URL (no trailing slash) of a local server hosting the fixture site."""
    root = tmp_path_factory.mktemp("site")
    shutil.copytree(FIXTURES / "site", root, dirs_exist_ok=True)
    shutil.copytree(FIXTURES / "fonts", root / "fonts")
    handler = functools.partial(_QuietHandler, directory=str(root))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
