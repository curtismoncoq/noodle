"""msyf: grab, preview, edit and save a website's fonts.

The core API is `scan` and `save`; the CLI, HTTP server and page are adapters.
"""

from .catalog import Catalog, Entry, Metadata, Names
from .errors import MsyfError, MsyfWarning
from .save import save
from .scan import scan

__all__ = ["Catalog", "Entry", "Metadata", "MsyfError", "MsyfWarning", "Names", "save", "scan"]
