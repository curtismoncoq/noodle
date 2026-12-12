"""Core save: write selected catalog entries to disk."""

import mimetypes
import re
import warnings
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

from fontTools.ttLib import TTFont

from .catalog import Catalog, Entry
from .edits import apply_edits, final_names
from .errors import NoodleWarning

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

    Each font goes in a subfolder named after its final family, so the styles
    of one family end up together; raw files go directly in `dest`.

    `desktop` writes the native sfnt flavour (.ttf for glyf, .otf for CFF),
    unwrapped from WOFF/WOFF2, with no outline conversion. `web` writes WOFF2.
    `edits` (by entry id) are applied to the written copy. A subset group is
    merged into one file; if merging fails, each subset is written separately
    (with the group's edits) and an `NoodleWarning` is issued.
    Entries in `raw` (typically unparseable ones) are written as their original
    captured bytes, named from the URL basename (for a `data:` URL, the entry id
    plus an extension for its media type), regardless of `format`.
    """
    if format not in FORMATS:
        raise ValueError(f"unsupported format: {format!r}")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    paths = []
    for entry_id in selection:
        entry = catalog.get(entry_id)
        entry_edits = edits.get(entry_id, {})
        try:
            parts = [(entry, entry.open_font())]
        except Exception as e:
            if not entry.subsets:
                raise
            final = final_names(entry.names, entry_edits)
            warnings.warn(
                f"Could not merge the {len(entry.subsets)} subsets of "
                f"{_stem(entry, final.family, final.style)} "
                f"({type(e).__name__}: {e}); saving them as separate files.",
                NoodleWarning,
                stacklevel=2,
            )
            parts = [(s, s.open_font()) for s in entry.subsets]
        for part, font in parts:
            paths.append(_write(dest, part, font, format, entry_edits))
    for entry_id in raw:
        entry = catalog.get(entry_id)
        url = entry.source_urls[0]
        if url.startswith("data:"):  # the URL is the payload: name it from the entry
            media_type = re.split("[;,]", url.removeprefix("data:"), maxsplit=1)[0]
            path = _unique_path(dest, entry.id, mimetypes.guess_extension(media_type) or ".bin")
        else:
            basename = _url_basename(entry)
            stem = _sanitise(basename.stem) or entry.id
            path = _unique_path(dest, stem, _sanitise(basename.suffix))
        path.write_bytes(entry.data)
        paths.append(path)
    return paths


def _write(dest: Path, entry: Entry, font: TTFont, format: str, entry_edits: dict) -> Path:
    if entry.names_deduced:  # the font's own names are junk: write the deduced ones
        entry_edits = {"family": entry.names.family, "style": entry.names.style, **entry_edits}
    apply_edits(font, entry.names, entry_edits)
    final = final_names(entry.names, entry_edits)
    if format == "web":
        font.flavor = "woff2"
        ext = ".woff2"
    else:
        font.flavor = None
        ext = ".otf" if entry.flavour == "cff" else ".ttf"
    folder = dest / _folder(final.family)  # one subfolder per family
    folder.mkdir(exist_ok=True)
    path = _unique_path(folder, _stem(entry, final.family, final.style), ext)
    font.save(path)
    return path


def _sanitise(text: str) -> str:
    return re.sub(r'[\s/\\:*?"<>|\x00-\x1f\x7f]+', "", text)  # incl. DEL


def _folder(family: str | None) -> str:
    """The family's folder name: spaces kept, path-unsafe characters dropped ("" if none)."""
    return re.sub(r'[/\\:*?"<>|\x00-\x1f\x7f]+', "", family or "").strip().lstrip(".")


def _stem(entry: Entry, family: str | None, style: str | None) -> str:
    if family:
        stem = _sanitise(f"{family}-{style}" if style else family)
        if stem:
            return stem
    return _sanitise(_url_basename(entry).stem) or entry.id


def _url_basename(entry: Entry) -> PurePosixPath:
    return PurePosixPath(unquote(urlparse(entry.source_urls[0]).path))


def _unique_path(dest: Path, stem: str, ext: str) -> Path:
    stem = stem.lstrip(".") or "font"  # a leading dot would hide the file
    path = dest / f"{stem}{ext}"
    n = 2
    while path.exists():
        path = dest / f"{stem}-{n}{ext}"
        n += 1
    return path
