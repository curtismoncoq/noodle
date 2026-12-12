from pathlib import Path

from fontTools.ttLib import TTFont

from noodle import save, scan


def _save_one(fixture_site: str, dest: Path, edits: dict) -> Path:
    with scan(f"{fixture_site}/index.html") as catalog:
        entry = catalog.entries[0]
        [path] = save(
            catalog, selection=[entry.id], edits={entry.id: edits}, format="desktop", dest=dest
        )
    return path


def _names(path: Path) -> dict[int, str | None]:
    name = TTFont(path)["name"]
    return {i: name.getDebugName(i) for i in (1, 2, 4, 6, 16, 17)}


def test_family_and_style_edit_derives_consistent_names_and_filename(fixture_site, tmp_path):
    path = _save_one(fixture_site, tmp_path, {"family": "Fixture Sans", "style": "Bold"})

    assert path == tmp_path / "Fixture Sans" / "FixtureSans-Bold.ttf"
    assert _names(path) == {
        1: "Fixture Sans",
        2: "Bold",
        4: "Fixture Sans Bold",
        6: "FixtureSans-Bold",
        16: "Fixture Sans",
        17: "Bold",
    }


def test_non_ribbi_style_moves_weight_into_legacy_family(fixture_site, tmp_path):
    path = _save_one(fixture_site, tmp_path, {"family": "Fixture Sans", "style": "SemiBold Italic"})

    assert path == tmp_path / "Fixture Sans" / "FixtureSans-SemiBoldItalic.ttf"
    assert _names(path) == {
        1: "Fixture Sans SemiBold",
        2: "Italic",
        4: "Fixture Sans SemiBold Italic",
        6: "FixtureSans-SemiBoldItalic",
        16: "Fixture Sans",
        17: "SemiBold Italic",
    }


def test_style_only_edit_keeps_original_family(fixture_site, tmp_path):
    path = _save_one(fixture_site, tmp_path, {"style": "Light"})

    assert path == tmp_path / "Inter" / "Inter-Light.ttf"
    assert _names(path) == {
        1: "Inter Light",
        2: "Regular",
        4: "Inter Light",
        6: "Inter-Light",
        16: "Inter",
        17: "Light",
    }


def test_explicit_overrides_win_over_derived_names(fixture_site, tmp_path):
    edits = {
        "family": "Fixture Sans",
        "style": "Medium",
        "full": "Fixture Sans Medium Custom",
        "postscript": "FixSans-Med",
        "typographic_family": "Fixture",
        "typographic_subfamily": "Sans Medium",
    }
    path = _save_one(fixture_site, tmp_path, edits)

    assert path == tmp_path / "Fixture Sans" / "FixtureSans-Medium.ttf"
    assert _names(path) == {
        1: "Fixture Sans Medium",
        2: "Regular",
        4: "Fixture Sans Medium Custom",
        6: "FixSans-Med",
        16: "Fixture",
        17: "Sans Medium",
    }


def test_metadata_edits_are_written(fixture_site, tmp_path):
    edits = {
        "version": "Version 9.000; edited",
        "designer": "Jane Designer",
        "vendor": "Example Foundry",
        "vendor_id": "EXF",
        "copyright": "Copyright 2026 Example",
    }
    path = _save_one(fixture_site, tmp_path, edits)

    font = TTFont(path)
    name = font["name"]
    assert name.getDebugName(5) == "Version 9.000; edited"
    assert name.getDebugName(9) == "Jane Designer"
    assert name.getDebugName(8) == "Example Foundry"
    assert name.getDebugName(0) == "Copyright 2026 Example"
    assert font["OS/2"].achVendID == "EXF "
    # metadata-only edits leave the font's names and filename alone
    assert path == tmp_path / "Inter" / "Inter-Regular.ttf"
    assert _names(path)[1] == "Inter"
    assert _names(path)[6] == "Inter-Regular"


def test_edits_leave_captured_source_untouched(fixture_site, tmp_path):
    original = (Path(__file__).parent / "fixtures/fonts/Inter-Regular.woff2").read_bytes()
    with scan(f"{fixture_site}/index.html") as catalog:
        entry = catalog.entries[0]
        edits = {entry.id: {"family": "Fixture Sans", "copyright": "Mine"}}
        save(catalog, selection=[entry.id], edits=edits, format="desktop", dest=tmp_path)

        assert entry.data == original
        assert entry.names.family == "Inter"
        assert entry.open_font()["name"].getDebugName(0) == "Copyright 2016 The Inter Project Authors"


def test_catalog_entry_reports_editable_metadata(fixture_site):
    with scan(f"{fixture_site}/index.html") as catalog:
        meta = catalog.entries[0].metadata

    assert meta.version == "Version 4.001;git-9221beed3"
    assert meta.designer == "Rasmus Andersson"
    assert meta.vendor == "rsms"
    assert meta.vendor_id == "RSMS"
    assert meta.copyright == "Copyright 2016 The Inter Project Authors"


def test_name_override_alone_sets_only_that_record(fixture_site, tmp_path):
    original = Path(__file__).parent / "fixtures/fonts/Inter-Regular.woff2"
    path = _save_one(fixture_site, tmp_path, {"postscript": "Custom-PS"})

    assert _names(path) == _names(original) | {6: "Custom-PS"}


def test_os2_edits_are_skipped_for_a_font_without_os2(fixture_site, tmp_path):
    with scan(f"{fixture_site}/no-os2.html") as catalog:
        [entry] = catalog.entries
        assert entry.error is None
        edits = {entry.id: {"vendor_id": "EXF", "fs_type": "0", "designer": "Jane Designer"}}
        [path] = save(catalog, selection=[entry.id], edits=edits, format="desktop", dest=tmp_path)

    font = TTFont(path)
    assert "OS/2" not in font
    assert font["name"].getDebugName(9) == "Jane Designer"


def test_vendor_id_padded_with_nul_bytes_is_reported_without_them(fixture_site):
    with scan(f"{fixture_site}/vendor-nul.html") as catalog:
        assert catalog.entries[0].metadata.vendor_id == "AB"
