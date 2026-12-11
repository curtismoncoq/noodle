"""Core save: write selected catalog entries to disk."""

import re
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

from .catalog import Catalog, Entry

FORMATS = ("desktop", "web")


def save(
    catalog: Catalog,
    selection: list[str],
    edits: dict[str, dict],
    format: str,
    dest: Path,
    raw: Sequence[str] = (),
) -> list[Path]:
    """Write each selected entry into `dest` (created if needed); return the paths.

    `desktop` writes the native sfnt flavour (.ttf for glyf, .otf for CFF),
    unwrapped from WOFF/WOFF2, with no outline conversion. `web` writes WOFF2.
    Entries in `raw` (typically unparseable ones) are written as their original
    captured bytes, named from the URL basename, regardless of `format`.
    """
    if format not in FORMATS:
        raise ValueError(f"unsupported format: {format!r}")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    paths = []
    for entry_id in selection:
        entry = catalog.get(entry_id)
        font = entry.open_font()
        if format == "web":
            font.flavor = "woff2"
            ext = ".woff2"
        else:
            font.flavor = None
            ext = ".otf" if entry.flavour == "cff" else ".ttf"
        path = _unique_path(dest, _stem(entry), ext)
        font.save(path)
        paths.append(path)
    for entry_id in raw:
        entry = catalog.get(entry_id)
        basename = _url_basename(entry)
        stem = _sanitise(basename.stem) or entry.id
        path = _unique_path(dest, stem, _sanitise(basename.suffix))
        path.write_bytes(entry.data)
        paths.append(path)
    return paths


def _sanitise(text: str) -> str:
    return re.sub(r'[\s/\\:*?"<>|\x00-\x1f]+', "", text)


def _stem(entry: Entry) -> str:
    family, style = entry.names.family, entry.names.style
    if family:
        stem = _sanitise(f"{family}-{style}" if style else family)
        if stem:
            return stem
    return _sanitise(_url_basename(entry).stem) or entry.id


def _url_basename(entry: Entry) -> PurePosixPath:
    return PurePosixPath(unquote(urlparse(entry.source_urls[0]).path))


def _unique_path(dest: Path, stem: str, ext: str) -> Path:
    path = dest / f"{stem}{ext}"
    n = 2
    while path.exists():
        path = dest / f"{stem}-{n}{ext}"
        n += 1
    return path
