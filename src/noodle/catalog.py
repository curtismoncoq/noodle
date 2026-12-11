"""Catalog: parsed font entries built from captures."""

import hashlib
import io
import re
import shutil
import tempfile
from collections.abc import Collection, Iterable
from dataclasses import astuple, dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

from fontTools import unicodedata
from fontTools.merge import Merger
from fontTools.ttLib import TTFont

from .capture import Capture, FontFace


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
class Metadata:
    version: str | None = None
    designer: str | None = None
    vendor: str | None = None
    vendor_id: str | None = None  # OS/2 achVendID
    copyright: str | None = None
    license: str | None = None
    license_url: str | None = None
    fs_type: int | None = None  # OS/2 embedding flag; 0 = installable
    fs_type_label: str | None = None


@dataclass
class Entry:
    id: str
    source_urls: list[str]
    path: Path  # captured bytes, in the catalog's temp dir
    names: Names = field(default_factory=Names)
    metadata: Metadata = field(default_factory=Metadata)
    flavour: str | None = None  # "truetype" | "cff"
    blocks: list[Block] = field(default_factory=list)  # mapped code points only
    axes: list[Axis] = field(default_factory=list)  # empty for static fonts
    icon: bool = False  # most mapped code points are in a Private Use Area
    weight: int | None = None  # OS/2 usWeightClass
    italic: bool = False  # OS/2 fsSelection italic bit
    # True when the font's own names were junk and `names` came from its
    # @font-face rule and URL; `save` then writes them into the font.
    names_deduced: bool = False
    own_names: Names | None = None  # the font's own names, kept when `names` were deduced
    face: FontFace | None = None  # the @font-face rule that loaded it, if any
    error: str | None = None  # set when the bytes could not be parsed
    # Unicode-range subsets of one face, grouped into this entry and merged on
    # demand. Empty for an ordinary entry.
    subsets: list["Entry"] = field(default_factory=list)

    @property
    def data(self) -> bytes:
        """The font's bytes; for a subset group, the merged font (may raise)."""
        if self.subsets:
            buf = io.BytesIO()
            self.open_font().save(buf)
            return buf.getvalue()
        return self.path.read_bytes()

    def open_font(self) -> TTFont:
        if self.subsets:
            fonts = [s.open_font() for s in self.subsets]
            # Merger silently drops fvar/CFF2, turning variable subsets static.
            if any(tag in f for f in fonts for tag in ("fvar", "CFF2")):
                raise ValueError("variable-font subsets can't be merged")
            return Merger().merge(fonts)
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


def _is_icon(code_points: Collection[int]) -> bool:
    """Most of the mapped code points are in a Private Use Area."""
    return sum(map(_is_private_use, code_points)) * 2 > len(code_points)


def _parse(entry: Entry) -> None:
    """Fill in the entry from its font, or set `error` and leave the rest empty."""
    try:
        font = entry.open_font()
        font.ensureDecompiled()  # tables load lazily; surface corrupt ones here
        name = font["name"] if "name" in font else None

        def get(name_id):
            return name.getDebugName(name_id) if name else None

        names = Names(
            family=get(1),
            style=get(2),
            full=get(4),
            postscript=get(6),
            typographic_family=get(16),
            typographic_subfamily=get(17),
        )
        cmap = font.getBestCmap() or {}
        axes = []
        if "fvar" in font:
            axes = [
                Axis(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes
            ]
        metadata = Metadata(
            version=get(5),
            designer=get(9),
            vendor=get(8),
            vendor_id=font["OS/2"].achVendID.rstrip("\x00 ") if "OS/2" in font else None,
            copyright=get(0),
            license=get(13),
            license_url=get(14),
        )
        if "OS/2" in font:
            metadata.fs_type = font["OS/2"].fsType
            metadata.fs_type_label = fs_type_label(font["OS/2"].fsType)
        weight = font["OS/2"].usWeightClass if "OS/2" in font else None
        italic = bool(font["OS/2"].fsSelection & 1) if "OS/2" in font else False
        flavour = None
        if "glyf" in font:
            flavour = "truetype"
        elif "CFF " in font or "CFF2" in font:
            flavour = "cff"
    except Exception as e:  # any parse failure keeps the entry with its error
        entry.error = f"{type(e).__name__}: {e}"
        return
    entry.names = names
    entry.blocks = _blocks(cmap)
    entry.axes = axes
    entry.icon = _is_icon(cmap)
    entry.metadata = metadata
    entry.flavour = flavour
    entry.weight = weight
    entry.italic = italic


_FS_TYPE_USAGE = {0: "Installable", 2: "Restricted", 4: "Preview & Print", 8: "Editable"}
_FS_TYPE_FLAGS = {0x100: "no subsetting", 0x200: "bitmap only"}


def fs_type_label(fs_type: int) -> str:
    """Human label for an OS/2 fsType, e.g. 0x104 -> "Preview & Print, no subsetting"."""
    usage = _FS_TYPE_USAGE.get(fs_type & 0xF, f"Unknown ({fs_type & 0xF})")
    return ", ".join([usage] + [label for bit, label in _FS_TYPE_FLAGS.items() if fs_type & bit])


def _blocks(code_points: Iterable[int]) -> list[Block]:
    blocks: list[Block] = []
    for cp in sorted(code_points):
        name = unicodedata.block(chr(cp))
        if not blocks or blocks[-1].name != name:
            blocks.append(Block(name, []))
        blocks[-1].code_points.append(cp)
    return blocks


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
    tempdir = Path(tempfile.mkdtemp(prefix="noodle-"))
    entries = []
    faces = {}
    for group in _dedupe(captures):
        best = group[0]
        entry_id = hashlib.sha256(best.data).hexdigest()[:12]
        path = tempdir / entry_id
        path.write_bytes(best.data)
        urls = list(dict.fromkeys(c.url for c in group))
        entry = Entry(id=entry_id, source_urls=urls, path=path)
        _parse(entry)
        entries.append(entry)
        faces[entry_id] = best.face
    entries = _group_subsets(entries, faces, tempdir)
    entries = _fold_partial_copies(entries)
    for entry in entries:
        entry.face = faces.get(entry.subsets[0].id if entry.subsets else entry.id)
    _deduce_names(entries)
    return Catalog(url=url, entries=entries, tempdir=tempdir)


_WEIGHT_STYLES = {
    100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium",
    600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Black",
}
# "extra light" -> "ExtraLight"
_MODIFIERS = {"extra", "ultra", "semi", "demi"}
_STYLE_WORDS = {w.lower() for w in _WEIGHT_STYLES.values()} | _MODIFIERS | {
    "italic", "oblique", "hairline", "book", "heavy", "ultralight", "demibold", "ultrabold",
    "normal", "roman",
}
# Tokens that say nothing about the font: file formats, path words, "variable".
_NOISE = {"woff2", "woff", "ttf", "otf", "eot", "svg", "font", "fonts", "webfont", "webfonts",
          "file", "files", "download", "static", "assets", "variable", "vf"}
_VERSION = re.compile(r"v?\d+")
_HASH = re.compile(r"[0-9a-f]{16,}|(?=.*\d)(?=.*[a-zA-Z])[A-Za-z0-9]{20,}")


def _usable(name: str | None) -> bool:
    return bool(name) and any(ch.isalnum() for ch in name)  # type: ignore[union-attr]


def _tokens(text: str) -> list[str]:
    """Words of a name, without version numbers, hashes or format words."""
    words = re.split(r"[-_\s.]+", text)
    return [w for w in words if w and not _VERSION.fullmatch(w) and not _HASH.fullmatch(w)
            and w.lower() not in _NOISE]


def _split(tokens: list[str]) -> tuple[list[str], list[str]]:
    """['acme', 'Grotesk', 'Bold', 'Italic'] -> (['acme', 'Grotesk'], ['Bold', 'Italic']).

    The style is the trailing run of style words, so 'Gentium Book Plus Regular'
    keeps its 'Book'."""
    cut = len(tokens)
    while cut > 0 and tokens[cut - 1].lower() in _STYLE_WORDS:
        cut -= 1
    return tokens[:cut], tokens[cut:]


def _url_name(url: str) -> tuple[list[str], list[str]]:
    """Family and style words from a font URL.

    Takes the last path segment that names something, so ".../Px-Grotesk-Thin.woff2"
    and ".../acme:fixture-grotesk::bold@1.1.0/woff2" both work. A segment split by
    colons is read as fields (vendor:family::style): the family is the longest
    field that isn't style words.
    """
    if url.startswith("data:"):
        return [], []
    for segment in reversed(urlparse(url).path.split("/")):
        segment = re.sub(r"@[\w.]*$", "", unquote(segment))
        segment = re.sub(r"\.(woff2?|ttf|otf|eot|svg)$", "", segment, flags=re.I)
        fields = [_split(_tokens(f)) for f in segment.split(":")]
        family = max((fam for fam, _ in fields), key=lambda f: len("".join(f)), default=[])
        style = [w for _, st in fields for w in st]
        if family or style:
            return family, style
    return [], []


def _style_name(words: list[str]) -> str | None:
    """['extra', 'light', 'italic'] -> 'ExtraLight Italic'; ['regular', 'italic'] -> 'Italic'."""
    out: list[str] = []
    for w in words:
        if out and out[-1].lower() in _MODIFIERS:
            out[-1] += w.capitalize()
        else:
            out.append(w if w[:1].isupper() else w.capitalize())
    if len(out) > 1:
        out = [w for w in out if w.lower() not in ("regular", "normal", "roman")]
    return " ".join(out) or None


def _family_name(words: list[str]) -> str:
    """Words as written; all-lowercase ones (from URLs and slugs) get capitals."""
    def cap(w: str) -> str:
        if not w.islower():
            return w
        return w.upper() if re.fullmatch(r"[ivx]+", w) and len(w) > 1 else w.capitalize()
    return " ".join(map(cap, words))


def _deduce_names(entries: list[Entry]) -> None:
    """Replace junk internal names (e.g. ".\x7f", "?") with ones read from each font's
    @font-face rule and URL, e.g. 'Px Grotesk' + Px-Grotesk-Thin-Italic.woff2 ->
    'Px Grotesk' / 'Thin Italic'.

    The rule's family and the URL can disagree: some sites give every style its own
    rule ("acme-grotesk-bold-1-1-0"), or an alias ("featured"). A rule's family that
    contains the URL's (or is contained by it) is trimmed to the shorter; otherwise
    the name more of the page's fonts share wins.
    """
    junk = [e for e in entries if not e.error and not _usable(e.names.typographic_family or e.names.family)]
    guesses = []
    for entry in junk:
        face_family, face_style = _split(_tokens(entry.face.family)) if entry.face and _usable(entry.face.family) else ([], [])
        url_family, url_style = _url_name(entry.source_urls[0])
        guesses.append((entry, face_family, face_style, url_family, url_style))
    key = lambda words: " ".join(words).lower()  # noqa: E731
    votes: dict[str, int] = {}
    for _, face_family, _, url_family, _ in guesses:
        for words in {key(face_family), key(url_family)} - {""}:
            votes[words] = votes.get(words, 0) + 1
    for entry, face_family, face_style, url_family, url_style in guesses:
        f, u = {w.lower() for w in face_family}, {w.lower() for w in url_family}
        if not u or (f and (f <= u or u <= f) and len(face_family) <= len(url_family)):
            family = face_family
        elif not f or f <= u or u <= f:
            family = url_family
        else:
            family = url_family if votes[key(url_family)] > votes[key(face_family)] else face_family
        if not family:
            continue
        style = (_style_name(url_style) or _style_name(face_style)
                 or _os2_style(entry) or (_css_style(entry.face) if entry.face else "Regular"))
        name = _family_name(family)
        entry.own_names = entry.names
        entry.names = Names(
            family=name,
            style=style,
            full=f"{name} {style}",
            postscript=f"{name}-{style}".replace(" ", ""),
            typographic_family=name,
            typographic_subfamily=style,
        )
        entry.names_deduced = True


def _os2_style(entry: Entry) -> str | None:
    """'Bold Italic' from the font's own OS/2 weight class and italic bit. A variable
    font spans its weights, so it's just Regular or Italic."""
    if entry.axes:
        return "Italic" if entry.italic else "Regular"
    if entry.weight is None:
        return None
    weight = min(_WEIGHT_STYLES, key=lambda w: abs(w - entry.weight))  # type: ignore[operator]
    if entry.italic:
        return "Italic" if weight == 400 else f"{_WEIGHT_STYLES[weight]} Italic"
    return _WEIGHT_STYLES[weight]


def _css_style(face: FontFace) -> str:
    """'Light Italic' from font-weight 300 / font-style italic."""
    try:
        weight = min(_WEIGHT_STYLES, key=lambda w: abs(w - float(face.weight.split()[0])))
    except ValueError:
        weight = 400
    italic = face.style.split()[0] in ("italic", "oblique") if face.style else False
    if italic:
        return "Italic" if weight == 400 else f"{_WEIGHT_STYLES[weight]} Italic"
    return _WEIGHT_STYLES[weight]


def _group_subsets(
    entries: list[Entry], faces: dict[str, FontFace | None], tempdir: Path
) -> list[Entry]:
    """Group entries that are unicode-range subsets of one face into one entry.

    Members share declared family, weight and style and internal names, and
    each declares a unicode-range. Ranges may overlap (Google Fonts subsets
    all claim the space, for one). A group takes the place of its first member.
    """
    groups: dict[tuple, list[Entry]] = {}
    for entry in entries:
        face = faces[entry.id]
        if entry.error is None and face is not None and face.unicode_range:
            key = (face.family.lower(), face.weight, face.style, astuple(entry.names), entry.flavour)
            try:
                _parse_unicode_range(face.unicode_range)
            except ValueError:
                continue  # malformed unicode-range: leave the entry ungrouped
            groups.setdefault(key, []).append(entry)
    replaced: dict[str, Entry | None] = {}
    for members in groups.values():
        if len(members) < 2:
            continue
        group_id = hashlib.sha256("".join(m.id for m in members).encode()).hexdigest()[:12]
        group = Entry(
            id=group_id,
            source_urls=[u for m in members for u in m.source_urls],
            path=tempdir / group_id,
            names=members[0].names,
            metadata=members[0].metadata,
            flavour=members[0].flavour,
            axes=members[0].axes,
            weight=members[0].weight,
            italic=members[0].italic,
            subsets=members,
        )
        # Coverage from the members' cmaps, so scanning never has to merge.
        code_points = {cp for m in members for b in m.blocks for cp in b.code_points}
        group.blocks = _blocks(code_points)
        group.icon = _is_icon(code_points)
        replaced[members[0].id] = group
        replaced.update({m.id: None for m in members[1:]})
    result = []
    for entry in entries:
        new = replaced.get(entry.id, entry)
        if new is not None:
            result.append(new)
    return result


def _fold_partial_copies(entries: list[Entry]) -> list[Entry]:
    """Drop entries that are a smaller cut of another captured font.

    Sites that preview text (Google Fonts specimens, for one) load the face
    they show plus tiny files holding only the glyphs of a sample string.
    When a font's names, version, axes and outlines kind match another's and
    its characters are all covered by it, the bigger one stands for both.
    """

    def key(e: Entry) -> tuple:
        axes = tuple(astuple(a) for a in e.axes)
        return (astuple(e.names), e.metadata.version, axes, e.flavour, e.weight, e.italic)

    def coverage(e: Entry) -> set[int]:
        return {cp for b in e.blocks for cp in b.code_points}

    readable = [e for e in entries if e.error is None]
    dropped: set[str] = set()
    for small in sorted(readable, key=lambda e: len(coverage(e))):
        cps = coverage(small)
        big = next(
            (
                e for e in readable
                if e is not small and e.id not in dropped and key(e) == key(small)
                and len(coverage(e)) > len(cps) and cps <= coverage(e)
            ),
            None,
        )
        if big is not None:
            big.source_urls += [u for u in small.source_urls if u not in big.source_urls]
            dropped.add(small.id)
    return [e for e in entries if e.id not in dropped]


def _parse_unicode_range(text: str) -> list[tuple[int, int]]:
    """`U+0025-00FF, U+4??` -> [(0x25, 0xFF), (0x400, 0x4FF)]."""
    ranges = []
    for part in text.split(","):
        part = part.strip().upper().removeprefix("U+")
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            ranges.append((int(lo, 16), int(hi.strip().removeprefix("U+"), 16)))
        else:
            ranges.append((int(part.replace("?", "0"), 16), int(part.replace("?", "F"), 16)))
    return ranges
