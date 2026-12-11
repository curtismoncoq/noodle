"""Catalog: parsed font entries built from captures."""

import hashlib
import io
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from fontTools.ttLib import TTFont

from .capture import Capture


@dataclass
class Names:
    family: str | None = None
    style: str | None = None
    full: str | None = None
    postscript: str | None = None
    typographic_family: str | None = None
    typographic_subfamily: str | None = None


@dataclass
class Entry:
    id: str
    source_urls: list[str]
    path: Path  # captured bytes, in the catalog's temp dir
    names: Names = field(default_factory=Names)
    flavour: str | None = None  # "truetype" | "cff"
    icon: bool = False  # most mapped code points are in a Private Use Area
    error: str | None = None  # set when the bytes could not be parsed

    @property
    def data(self) -> bytes:
        return self.path.read_bytes()

    def open_font(self) -> TTFont:
        return TTFont(io.BytesIO(self.data))


@dataclass
class Catalog:
    url: str
    entries: list[Entry]
    tempdir: Path

    def get(self, entry_id: str) -> Entry:
        return next(e for e in self.entries if e.id == entry_id)

    def close(self) -> None:
        """Delete captured bytes from disk."""
        shutil.rmtree(self.tempdir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _is_private_use(code_point: int) -> bool:
    return (
        0xE000 <= code_point <= 0xF8FF
        or 0xF0000 <= code_point <= 0xFFFFD
        or 0x100000 <= code_point <= 0x10FFFD
    )


def _parse(entry: Entry) -> None:
    try:
        font = entry.open_font()
    except Exception as e:  # any parse failure keeps the entry with its error
        entry.error = f"{type(e).__name__}: {e}"
        return
    name = font["name"] if "name" in font else None

    def get(name_id):
        return name.getDebugName(name_id) if name else None

    entry.names = Names(
        family=get(1),
        style=get(2),
        full=get(4),
        postscript=get(6),
        typographic_family=get(16),
        typographic_subfamily=get(17),
    )
    cmap = font.getBestCmap() or {}
    entry.icon = sum(map(_is_private_use, cmap)) * 2 > len(cmap)
    if "glyf" in font:
        entry.flavour = "truetype"
    elif "CFF " in font or "CFF2" in font:
        entry.flavour = "cff"


# Source preference when the same face is captured more than once.
_FORMAT_RANK = {b"wOF2": 0, b"wOFF": 1}

# Tables a WOFF2 round trip may rewrite; the rest are byte-identical across formats.
_UNSTABLE_TABLES = {"glyf", "loca", "hmtx", "head", "DSIG"}


def _face_key(data: bytes) -> str:
    """Identify a face independent of its container (WOFF2, WOFF, TTF/OTF)."""
    try:
        font = TTFont(io.BytesIO(data))
        digest = hashlib.sha256()
        for tag in sorted(font.reader.keys()):
            if tag not in _UNSTABLE_TABLES:
                digest.update(tag.encode() + font.reader[tag])
        return "face:" + digest.hexdigest()
    except Exception:  # unparseable: only identical bytes are duplicates
        return "bytes:" + hashlib.sha256(data).hexdigest()


def _dedupe(captures: list[Capture]) -> list[list[Capture]]:
    """Group captures of the same face, preferred source first, in first-seen order."""
    groups: dict[str, list[Capture]] = {}
    for cap in captures:
        groups.setdefault(_face_key(cap.data), []).append(cap)
    return [
        sorted(group, key=lambda c: _FORMAT_RANK.get(c.data[:4], 2))
        for group in groups.values()
    ]


def build_catalog(url: str, captures: list[Capture]) -> Catalog:
    tempdir = Path(tempfile.mkdtemp(prefix="msyf-"))
    entries = []
    for group in _dedupe(captures):
        best = group[0]
        entry_id = hashlib.sha256(best.data).hexdigest()[:12]
        path = tempdir / entry_id
        path.write_bytes(best.data)
        urls = list(dict.fromkeys(c.url for c in group))
        entry = Entry(id=entry_id, source_urls=urls, path=path)
        _parse(entry)
        entries.append(entry)
    return Catalog(url=url, entries=entries, tempdir=tempdir)
