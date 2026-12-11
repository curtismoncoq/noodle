"""Shared test fixtures.

`fixture_site` serves a copy of tests/fixtures/site/ from a temp directory,
with tests/fixtures/fonts/ mounted at /fonts/. Add pages to site/ and fonts to
fonts/; reference fonts from pages as "/fonts/<file>".
"""

import functools
import http.server
import shutil
import threading
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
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
