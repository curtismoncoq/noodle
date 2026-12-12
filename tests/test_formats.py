from fontTools.ttLib import TTFont

from noodle import save, scan


def test_save_web_writes_woff2_for_truetype_font(fixture_site, tmp_path):
    with scan(f"{fixture_site}/index.html") as catalog:
        ids = [e.id for e in catalog.entries]
        paths = save(catalog, selection=ids, edits={}, format="web", dest=tmp_path)

    assert paths == [tmp_path / "Inter" / "Inter-Regular.woff2"]
    font = TTFont(paths[0])
    assert font.flavor == "woff2"
    assert "glyf" in font
    assert font.getBestCmap()[ord("A")]


def test_save_desktop_writes_otf_for_cff_font(fixture_site, tmp_path):
    with scan(f"{fixture_site}/cff.html") as catalog:
        ids = [e.id for e in catalog.entries]
        paths = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert paths == [tmp_path / "Inter" / "Inter-Bold.otf"]
    font = TTFont(paths[0])
    assert font.flavor is None
    assert "CFF " in font
    assert "glyf" not in font
    assert paths[0].read_bytes()[:4] == b"OTTO"
    assert font.getBestCmap()[ord("A")]


def test_save_web_writes_woff2_for_cff_font(fixture_site, tmp_path):
    with scan(f"{fixture_site}/cff.html") as catalog:
        ids = [e.id for e in catalog.entries]
        paths = save(catalog, selection=ids, edits={}, format="web", dest=tmp_path)

    assert paths == [tmp_path / "Inter" / "Inter-Bold.woff2"]
    assert paths[0].read_bytes()[:4] == b"wOF2"
    font = TTFont(paths[0])
    assert font.flavor == "woff2"
    assert "CFF " in font
    assert font.getBestCmap()[ord("A")]
