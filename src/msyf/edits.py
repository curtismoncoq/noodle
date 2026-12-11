"""Apply user edits (names and metadata) to a font before it is saved.

An entry's edits are a dict of field -> str. Missing keys leave the font as is;
an empty string removes a metadata record.

Name fields: `family` and `style` drive the derived names; `full`, `postscript`,
`typographic_family` and `typographic_subfamily` override them.
Metadata fields: the keys of `METADATA_NAME_IDS`, plus `vendor_id` and `fs_type`
(OS/2; the embedding flag as an integer or its decimal string, "0" = installable).
"""

from dataclasses import dataclass

from fontTools.ttLib import TTFont

from .catalog import Names

METADATA_NAME_IDS = {
    "copyright": 0,
    "version": 5,
    "vendor": 8,
    "designer": 9,
    "license": 13,
    "license_url": 14,
}

_OVERRIDE_NAME_IDS = {
    "full": 4,
    "postscript": 6,
    "typographic_family": 16,
    "typographic_subfamily": 17,
}


@dataclass
class FinalNames:
    family: str
    style: str
    full: str
    postscript: str
    typographic_family: str
    typographic_subfamily: str


def final_names(names: Names, edits: dict) -> FinalNames:
    family = edits.get("family") or names.typographic_family or names.family or ""
    style = edits.get("style") or names.typographic_subfamily or names.style or "Regular"
    return FinalNames(
        family=family,
        style=style,
        full=edits.get("full") or f"{family} {style}",
        postscript=edits.get("postscript") or f"{family}-{style}".replace(" ", ""),
        typographic_family=edits.get("typographic_family") or family,
        typographic_subfamily=edits.get("typographic_subfamily") or style,
    )


def legacy_names(family: str, style: str) -> tuple[str, str]:
    """Name IDs 1/2 under RIBBI rules: ID 2 is Regular, Bold, Italic or Bold Italic,
    and any other part of the style (e.g. "SemiBold") moves into ID 1."""
    words = style.split()
    italic = bool(words) and words[-1].lower() == "italic"
    weight = " ".join(words[:-1] if italic else words)
    bold = weight.lower() == "bold"
    if weight and not bold and weight.lower() != "regular":
        family = f"{family} {weight}"
    if italic:
        return family, "Bold Italic" if bold else "Italic"
    return family, "Bold" if bold else "Regular"


def apply_edits(font: TTFont, names: Names, edits: dict) -> None:
    if edits.get("family") or edits.get("style"):
        _apply_names(font, final_names(names, edits))
    else:  # overrides alone leave the other names as they are
        for field, name_id in _OVERRIDE_NAME_IDS.items():
            if edits.get(field):
                _set_name(font, name_id, edits[field])
    for field, name_id in METADATA_NAME_IDS.items():
        if field in edits:
            _set_name(font, name_id, edits[field])
    if "OS/2" in font:
        if "vendor_id" in edits:
            font["OS/2"].achVendID = edits["vendor_id"][:4].ljust(4)
        if "fs_type" in edits:
            font["OS/2"].fsType = int(edits["fs_type"])


def _apply_names(font: TTFont, final: FinalNames) -> None:
    legacy_family, legacy_style = legacy_names(final.family, final.style)
    _set_name(font, 1, legacy_family)
    _set_name(font, 2, legacy_style)
    _set_name(font, 4, final.full)
    _set_name(font, 6, final.postscript)
    _set_name(font, 16, final.typographic_family)
    _set_name(font, 17, final.typographic_subfamily)


def _set_name(font: TTFont, name_id: int, value: str) -> None:
    table = font["name"]
    table.removeNames(nameID=name_id)
    if value:
        table.setName(value, name_id, 3, 1, 0x409)
