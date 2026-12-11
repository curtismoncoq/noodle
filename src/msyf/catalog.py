"""Catalog: parsed font entries built from captures."""

import hashlib
import io
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from fontTools import unicodedata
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
class Block:
    """A Unicode block and the code points a font maps in it, ascending."""

    name: str
    code_points: list[int]


@dataclass
class Axis:
    """A variable-font axis from the `fvar` table."""

    tag: str
    min: float
    default: float
    max: float


@dataclass
class Entry:
    id: str
    source_urls: list[str]
    path: Path  # captured bytes, in the catalog's temp dir
    names: Names = field(default_factory=Names)
    flavour: str | None = None  # "truetype" | "cff"
    blocks: list[Block] = field(default_factory=list)  # mapped code points only
    axes: list[Axis] = field(default_factory=list)  # empty for static fonts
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
    entry.blocks = _blocks(font.getBestCmap() or {})
    if "fvar" in font:
        entry.axes = [
            Axis(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes
        ]
    if "glyf" in font:
        entry.flavour = "truetype"
    elif "CFF " in font or "CFF2" in font:
        entry.flavour = "cff"


def _blocks(cmap: dict[int, str]) -> list[Block]:
    blocks: list[Block] = []
    for cp in sorted(cmap):
        name = unicodedata.block(chr(cp))
        if not blocks or blocks[-1].name != name:
            blocks.append(Block(name, []))
        blocks[-1].code_points.append(cp)
    return blocks


def build_catalog(url: str, captures: list[Capture]) -> Catalog:
    tempdir = Path(tempfile.mkdtemp(prefix="msyf-"))
    entries = []
    for cap in captures:
        entry_id = hashlib.sha256(cap.data).hexdigest()[:12]
        path = tempdir / entry_id
        path.write_bytes(cap.data)
        entry = Entry(id=entry_id, source_urls=[cap.url], path=path)
        _parse(entry)
        entries.append(entry)
    return Catalog(url=url, entries=entries, tempdir=tempdir)
