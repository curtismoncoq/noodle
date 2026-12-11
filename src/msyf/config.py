"""Settings resolution: where fonts are saved and in which format."""

from pathlib import Path
from urllib.parse import urlparse

DEFAULT_FORMAT = "desktop"


def resolve_dest(url: str, out: str | Path | None = None) -> Path:
    """`--out`, else ~/Downloads, plus a `<domain>/` subfolder."""
    base = Path(out).expanduser() if out else Path.home() / "Downloads"
    domain = urlparse(url).hostname or "unknown"
    return base / domain
