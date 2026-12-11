"""Core save: write selected catalog entries to disk."""

import re
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

from .catalog import Catalog, Entry
from .edits import apply_edits, final_names

FORMATS = ("desktop",)


def save(
    catalog: Catalog,
    selection: list[str],
    edits: dict[str, dict],
    format: str,
    dest: Path,
) -> list[Path]:
    """Write each selected entry into `dest` (created if needed); return the paths.

    `desktop` writes the native sfnt flavour (.ttf for glyf, .otf for CFF),
    unwrapped from WOFF/WOFF2, with no outline conversion.
    """
    if format not in FORMATS:
        raise ValueError(f"unsupported format: {format!r}")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    paths = []
    for entry_id in selection:
        entry = catalog.get(entry_id)
        font = entry.open_font()
        font.flavor = None
        entry_edits = edits.get(entry_id, {})
        apply_edits(font, entry.names, entry_edits)
        final = final_names(entry.names, entry_edits)
        ext = ".otf" if entry.flavour == "cff" else ".ttf"
        path = _unique_path(dest, _stem(entry, final.family, final.style), ext)
        font.save(path)
        paths.append(path)
    return paths


def _sanitise(text: str) -> str:
    return re.sub(r'[\s/\\:*?"<>|\x00-\x1f]+', "", text)


def _stem(entry: Entry, family: str | None, style: str | None) -> str:
    if family:
        stem = _sanitise(f"{family}-{style}" if style else family)
        if stem:
            return stem
    basename = PurePosixPath(unquote(urlparse(entry.source_urls[0]).path)).stem
    return _sanitise(basename) or entry.id


def _unique_path(dest: Path, stem: str, ext: str) -> Path:
    path = dest / f"{stem}{ext}"
    n = 2
    while path.exists():
        path = dest / f"{stem}-{n}{ext}"
        n += 1
    return path
