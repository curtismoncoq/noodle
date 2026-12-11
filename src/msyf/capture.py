"""Browser capture: load a page in Chrome and collect the font bytes it receives."""

from dataclasses import dataclass
from urllib.parse import urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from .errors import MsyfError

FONT_EXTENSIONS = (".woff2", ".woff", ".ttf", ".otf")


@dataclass
class Capture:
    """One font response, as intercepted from the network (never re-fetched)."""

    url: str
    data: bytes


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
            page.on("response", lambda r: responses.append(r) if _is_font(r) else None)
            try:
                page.goto(url, wait_until="networkidle")
            except PlaywrightError as e:
                raise MsyfError(f"Could not load {url}: {str(e).splitlines()[0]}") from e
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_load_state("networkidle")
            if headed:
                input("Interact with the page, then press Enter to collect fonts… ")
            captures = []
            for r in responses:
                try:
                    if r.ok:
                        captures.append(Capture(url=r.url, data=r.body()))
                except PlaywrightError:
                    pass  # body no longer available (e.g. redirect); skip
            return captures
        finally:
            browser.close()
