"""Core scan: page URL -> catalog."""

from .capture import capture_fonts
from .catalog import Catalog, build_catalog


def scan(url: str, headed: bool = False) -> Catalog:
    """Load `url` in Chrome and return a catalog of the fonts it loaded.

    The catalog owns a temp dir holding captured bytes; call `catalog.close()`
    (or use it as a context manager) to delete it.
    """
    return build_catalog(url, capture_fonts(url, headed=headed))
