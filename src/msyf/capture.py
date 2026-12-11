"""Browser capture: load a page in Chrome and collect the font bytes it receives."""

import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from .errors import MsyfError

FONT_EXTENSIONS = (".woff2", ".woff", ".ttf", ".otf")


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
_SRC_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)\s]*))\s*\)""")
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


def capture_fonts(url: str, headed: bool = False) -> list[Capture]:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=not headed)
        except PlaywrightError as e:
            raise MsyfError(
                "Could not launch Google Chrome. Install Chrome, or run "
                "`uv run playwright install chromium`.\n" + str(e).splitlines()[0]
            ) from e
        try:
            page = browser.new_page()
            responses = []
            sheets = []

            def on_response(r):
                if _is_font(r):
                    responses.append(r)
                elif r.request.resource_type == "stylesheet":
                    sheets.append(r)

            page.on("response", on_response)
            try:
                page.goto(url, wait_until="networkidle")
            except PlaywrightError as e:
                raise MsyfError(f"Could not load {url}: {str(e).splitlines()[0]}") from e
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_load_state("networkidle")
            if headed:
                input("Interact with the page, then press Enter to collect fonts… ")
            faces = _read_font_faces(page, sheets)
            captures = []
            for r in responses:
                try:
                    if r.ok:
                        captures.append(Capture(url=r.url, data=r.body(), face=faces.get(r.url)))
                except PlaywrightError:
                    pass  # body no longer available (e.g. redirect); skip
            return captures
        finally:
            browser.close()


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
