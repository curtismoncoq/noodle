from fontTools.ttLib import TTFont

from noodle import save, scan


def test_same_face_in_several_formats_collapses_to_one_woff2_entry(fixture_site):
    with scan(f"{fixture_site}/duplicates.html") as catalog:
        inter = [e for e in catalog.entries if e.names.family == "Inter"]

        assert len(inter) == 1
        entry = inter[0]
        # Either WOFF2 URL may come first (network order); the WOFF never does.
        assert entry.source_urls[0] != f"{fixture_site}/fonts/Inter-Regular.woff"
        assert set(entry.source_urls) == {
            f"{fixture_site}/fonts/Inter-Regular.woff",
            f"{fixture_site}/fonts/Inter-Regular.woff2",
            f"{fixture_site}/fonts/Inter-Regular.woff2?copy",
        }
        assert entry.data[:4] == b"wOF2"


def test_mostly_private_use_font_is_flagged_as_icon_font(fixture_site):
    with scan(f"{fixture_site}/duplicates.html") as catalog:
        flags = {e.names.family: e.icon for e in catalog.entries}

    assert flags == {"Material Icons": True, "Inter": False}


def test_save_writes_only_selected_entries(fixture_site, tmp_path):
    with scan(f"{fixture_site}/duplicates.html") as catalog:
        icons = next(e for e in catalog.entries if e.icon)
        paths = save(catalog, selection=[icons.id], edits={}, format="desktop", dest=tmp_path)

    assert paths == [tmp_path / "Material Icons" / "MaterialIcons-Regular.ttf"]
    assert sorted(p for p in tmp_path.rglob("*") if p.is_file()) == paths
    assert TTFont(paths[0])["name"].getDebugName(1) == "Material Icons"


def test_save_with_empty_selection_writes_nothing(fixture_site, tmp_path):
    with scan(f"{fixture_site}/duplicates.html") as catalog:
        paths = save(catalog, selection=[], edits={}, format="desktop", dest=tmp_path)

    assert paths == []
    assert list(tmp_path.iterdir()) == []
