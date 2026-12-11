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
class Metadata:
    version: str | None = None
    designer: str | None = None
    vendor: str | None = None
    vendor_id: str | None = None  # OS/2 achVendID
    copyright: str | None = None


@dataclass
class Entry:
    id: str
    source_urls: list[str]
    path: Path  # captured bytes, in the catalog's temp dir
    names: Names = field(default_factory=Names)
    metadata: Metadata = field(default_factory=Metadata)
    flavour: str | None = None  # "truetype" | "cff"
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
    entry.metadata = Metadata(
        version=get(5),
        designer=get(9),
        vendor=get(8),
        vendor_id=font["OS/2"].achVendID.strip() if "OS/2" in font else None,
        copyright=get(0),
    )
    if "glyf" in font:
        entry.flavour = "truetype"
    elif "CFF " in font or "CFF2" in font:
        entry.flavour = "cff"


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
