from fontTools.ttLib import TTFont

from noodle import save, scan


def test_scan_finds_font_with_names_and_flavour(fixture_site):
    with scan(f"{fixture_site}/index.html") as catalog:
        assert len(catalog.entries) == 1
        entry = catalog.entries[0]
        assert entry.id
        assert entry.source_urls == [f"{fixture_site}/fonts/Inter-Regular.woff2"]
        assert entry.names.family == "Inter"
        assert entry.names.style == "Regular"
        assert entry.names.full == "Inter Regular"
        assert entry.names.postscript == "Inter-Regular"
        assert entry.flavour == "truetype"


def test_save_desktop_writes_native_ttf_named_family_style(fixture_site, tmp_path):
    dest = tmp_path / "out" / "example.com"  # does not exist yet

    with scan(f"{fixture_site}/index.html") as catalog:
        ids = [e.id for e in catalog.entries]
        paths = save(catalog, selection=ids, edits={}, format="desktop", dest=dest)

    assert paths == [dest / "Inter-Regular.ttf"]
    font = TTFont(paths[0])
    assert font.flavor is None  # unwrapped from WOFF2
    assert "glyf" in font
    assert font["name"].getDebugName(1) == "Inter"
    assert font["name"].getDebugName(2) == "Regular"
    assert font.getBestCmap()[ord("A")]


def test_save_adds_numeric_suffix_on_filename_collision(fixture_site, tmp_path):
    with scan(f"{fixture_site}/index.html") as catalog:
        ids = [e.id for e in catalog.entries]
        first = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)
        second = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert first == [tmp_path / "Inter-Regular.ttf"]
    assert second == [tmp_path / "Inter-Regular-2.ttf"]
