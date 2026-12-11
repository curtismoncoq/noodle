"""Settings resolution: where fonts are saved and in which format.

Defaults come from `~/.config/noodle/config.toml` (optional keys `out_dir` and
`format`); a missing file is fine.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .errors import NoodleError
from .save import FORMATS

DEFAULT_FORMAT = "desktop"


@dataclass(frozen=True)
class Settings:
    dest: Path
    format: str


def resolve(url: str, out: str | Path | None = None) -> Settings:
    """Resolve the save destination and default format for a run.

    Destination: `out`, else config `out_dir`, else ~/Downloads, plus `<domain>/`.
    """
    config = _load_config()
    base = out or config.get("out_dir")
    return Settings(dest=resolve_dest(url, base), format=config.get("format", DEFAULT_FORMAT))


def resolve_dest(url: str, out: str | Path | None = None) -> Path:
    """`out`, else ~/Downloads, plus a `<domain>/` subfolder."""
    base = Path(out).expanduser() if out else Path.home() / "Downloads"
    domain = urlparse(url).hostname or "unknown"
    return base / domain


def _load_config() -> dict[str, Any]:
    path = Path.home() / ".config" / "noodle" / "config.toml"
    try:
        with path.open("rb") as f:
            config = tomllib.load(f)
    except FileNotFoundError:
        return {}
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise NoodleError(f"{path}: invalid TOML: {e}") from None

    for key in config.keys() - {"out_dir", "format"}:
        raise NoodleError(f"{path}: unknown key {key!r} (expected out_dir or format)")
    out_dir = config.get("out_dir")
    if out_dir is not None and (not isinstance(out_dir, str) or not out_dir):
        raise NoodleError(f"{path}: out_dir must be a non-empty path string")
    if config.get("format", DEFAULT_FORMAT) not in FORMATS:
        raise NoodleError(f'{path}: format must be "desktop" or "web", got {config["format"]!r}')
    return config
