"""Browser capture: load a page in Chrome and collect the font bytes it receives."""

import re
import shlex
import sys
import time
import urllib.request
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Request
from playwright.sync_api import sync_playwright

from .errors import NoodleError

FONT_EXTENSIONS = (".woff2", ".woff", ".ttf", ".otf")
# Signatures sniffed in non-font responses. Apple's legacy "true" tag is left
# out: it also matches a JSON body of `true`.
FONT_MAGIC = (b"wOF2", b"wOFF", b"\x00\x01\x00\x00", b"OTTO")
# Resource types never sniffed for font bytes.
_NOT_FONT_TYPES = {"stylesheet", "document", "script", "image"}
IDLE_MS = 500  # the network counts as idle after this long with nothing in flight
IDLE_TIMEOUT_MS = 15_000  # give up waiting for idle on pages that never settle


@dataclass
class FontFace:
    """What an `@font-face` rule declares about the files in its `src`."""

    family: str
    weight: str = "400"
    style: str = "normal"
    unicode_range: str | None = None


@dataclass
class Capture:
    """One font response, as intercepted from the network (never re-fetched)."""

    url: str
    data: bytes
    face: FontFace | None = None  # the `@font-face` rule whose src loaded it


_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_FONT_FACE = re.compile(r"@font-face\s*\{([^}]*)\}", re.I)
_DECLARATION = re.compile(r"""([\w-]+)\s*:\s*((?:"[^"]*"|'[^']*'|\([^)]*\)|[^;"'(])*)""")
_SRC_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)\s]*))\s*\)""", re.I)
_WEIGHT_KEYWORDS = {"normal": "400", "bold": "700"}


def _parse_font_faces(css: str, base_url: str) -> dict[str, FontFace]:
    """Map each absolute `src` URL in `css` to the `@font-face` rule declaring it."""
    faces: dict[str, FontFace] = {}
    for block in _FONT_FACE.findall(_COMMENT.sub("", css)):
        decls = {k.lower(): v.strip() for k, v in _DECLARATION.findall(block)}
        if "font-family" not in decls or "src" not in decls:
            continue
        weight = decls.get("font-weight", "400").lower()
        face = FontFace(
            family=decls["font-family"].strip("\"'"),
            weight=_WEIGHT_KEYWORDS.get(weight, weight),
            style=decls.get("font-style", "normal").lower(),
            unicode_range=decls.get("unicode-range"),
        )
        for groups in _SRC_URL.findall(decls["src"]):
            src = "".join(groups)  # only one alternative matches
            if src and not src.startswith("data:"):
                faces.setdefault(urljoin(base_url, src), face)
    return faces


def _is_font(response) -> bool:
    if response.request.resource_type == "font":
        return True
    ctype = response.headers.get("content-type", "")
    if ctype.startswith("font/") or "font" in ctype:
        return True
    return urlparse(response.url).path.lower().endswith(FONT_EXTENSIONS)


def _track_network(page) -> dict:
    """Count requests in flight and when the network last changed."""
    state = {"inflight": 0, "last": time.monotonic()}

    def started(_):
        state["inflight"] += 1
        state["last"] = time.monotonic()

    def ended(_):
        state["inflight"] = max(0, state["inflight"] - 1)
        state["last"] = time.monotonic()

    page.on("request", started)
    page.on("requestfinished", ended)
    page.on("requestfailed", ended)
    return state


def _disable_cache(page) -> None:
    """Responses served from the browser cache have no body to read."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})


def _track_data_url_fonts(page) -> list[str]:
    """Collect `data:` URL fonts the page loads.

    Playwright hides `data:` requests, but Chrome's DevTools protocol reports
    them; their bytes are in the URL itself.
    """
    urls: list[str] = []
    cdp = page.context.new_cdp_session(page)
    cdp.on(
        "Network.requestWillBeSent",
        lambda e: urls.append(e["request"]["url"])
        if e.get("type") == "Font" and e["request"]["url"].startswith("data:")
        else None,
    )
    cdp.send("Network.enable")
    return urls


def _decode_data_url(url: str) -> bytes:
    with urllib.request.urlopen(url) as f:  # stdlib decodes base64 and %-escapes
        return f.read()


def _wait_for_network_idle(page, state: dict) -> None:
    """Wait until nothing has been in flight for IDLE_MS.

    Playwright's `wait_for_load_state("networkidle")` returns at once if the
    page already reached idle, so it misses requests started after scrolling.
    """
    deadline = time.monotonic() + IDLE_TIMEOUT_MS / 1000
    while time.monotonic() < deadline:
        quiet = time.monotonic() - state["last"]
        if state["inflight"] == 0 and quiet >= IDLE_MS / 1000:
            return
        page.wait_for_timeout(100)  # also pumps Playwright's event callbacks


def _launch(p, headed: bool):
    """Launch installed Google Chrome, else Playwright's bundled Chromium."""
    try:
        return p.chromium.launch(channel="chrome", headless=not headed)
    except PlaywrightError:
        pass
    try:
        return p.chromium.launch(headless=not headed)
    except PlaywrightError as e:
        install = shlex.join([sys.executable, "-m", "playwright", "install", "chromium"])
        raise NoodleError(
            f"Google Chrome isn't installed. Install it, or run `{install}` and try again."
        ) from e


def capture_fonts(url: str, headed: bool = False) -> list[Capture]:
    with sync_playwright() as p:
        browser = _launch(p, headed)
        try:
            page = browser.new_page()
            responses = []
            sheets = []

            def on_response(r):
                if _is_font(r):
                    responses.append(r)
                elif r.request.resource_type == "stylesheet":
                    sheets.append(r)
                elif r.request.resource_type not in _NOT_FONT_TYPES:
                    responses.append(r)  # kept only if its bytes look like a font

            page.on("response", on_response)
            # Only completed bodies are sniffed: body() on a still-open stream
            # (e.g. EventSource) would block forever.
            finished: set[Request] = set()
            page.on("requestfinished", finished.add)
            _disable_cache(page)
            activity = _track_network(page)
            data_urls = _track_data_url_fonts(page)
            try:
                page.goto(url, wait_until="load")
            except PlaywrightError as e:
                raise NoodleError(f"Could not load {url}: {str(e).splitlines()[0]}") from e
            _wait_for_network_idle(page, activity)
            page.evaluate("window.scrollTo(0, document.body?.scrollHeight ?? 0)")
            activity["last"] = time.monotonic()  # give lazy loaders time to start
            _wait_for_network_idle(page, activity)
            if headed:
                input("Interact with the page, then press Enter to collect fonts… ")
            faces = _read_font_faces(page, sheets)
            captures = []
            for r in responses:
                try:
                    if not r.ok:
                        continue
                    is_font = _is_font(r)
                    if not is_font and r.request not in finished:
                        continue
                    data = r.body()
                    if is_font or data[:4] in FONT_MAGIC:
                        captures.append(Capture(url=r.url, data=data, face=_face_for(r, faces)))
                except PlaywrightError:
                    pass  # body no longer available (e.g. redirect); skip
            for data_url in dict.fromkeys(data_urls):  # dedupe, keep order
                try:
                    captures.append(Capture(url=data_url, data=_decode_data_url(data_url)))
                except (ValueError, OSError):
                    pass  # malformed data: URL; Chrome couldn't have used it either
            return captures
        finally:
            browser.close()


def _face_for(response, faces: dict[str, FontFace]) -> FontFace | None:
    """The rule whose `src` named this response's URL or any URL that redirected to it."""
    request = response.request
    while request is not None:
        if request.url in faces:
            return faces[request.url]
        request = request.redirected_from
    return None


def _read_font_faces(page, sheets) -> dict[str, FontFace]:
    """`@font-face` rules from inline `<style>` and fetched stylesheets.

    Stylesheet text is read rather than the CSSOM, which hides the rules of
    cross-origin sheets (e.g. Google Fonts' CSS).
    """
    base = page.evaluate("document.baseURI")
    faces: dict[str, FontFace] = {}
    for css in page.evaluate("Array.from(document.querySelectorAll('style'), s => s.textContent)"):
        faces = _parse_font_faces(css, base) | faces
    for r in sheets:
        try:
            faces = _parse_font_faces(r.text(), r.url) | faces
        except PlaywrightError:
            pass  # body no longer available; skip
    return faces
