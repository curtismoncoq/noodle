"""Fonts whose internal names are junk get names from their @font-face rule and URL."""

from fontTools.ttLib import TTFont

from msyf import save, scan


def test_scan_deduces_names_from_font_face_and_url(fixture_site):
    with scan(f"{fixture_site}/obfuscated-names.html") as catalog:
        [entry] = catalog.entries
        assert entry.names.family == "Fixture Sans"
        assert entry.names.style == "Light Italic"


def test_save_writes_deduced_names_into_font_and_filename(fixture_site, tmp_path):
    with scan(f"{fixture_site}/obfuscated-names.html") as catalog:
        ids = [e.id for e in catalog.entries]
        [path] = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert path.name == "FixtureSans-LightItalic.ttf"
    name = TTFont(path)["name"]
    assert name.getDebugName(16) == "Fixture Sans"
    assert name.getDebugName(17) == "Light Italic"
    assert name.getDebugName(1) == "Fixture Sans Light"
    assert name.getDebugName(2) == "Italic"
