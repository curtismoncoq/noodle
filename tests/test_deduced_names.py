"""Fonts whose internal names are junk get names from their @font-face rule and URL."""

from fontTools.ttLib import TTFont

from noodle import save, scan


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


def test_stripped_fonts_with_a_family_per_style_regroup_by_url_and_weight(fixture_site):
    # One @font-face family per style (one an unrelated "featured" alias), names
    # empty, URL path "acme:fixture-grotesk::<style>@1.1.0/woff2".
    with scan(f"{fixture_site}/stripped-names.html") as catalog:
        names = sorted((e.names.family, e.names.style) for e in catalog.entries)
        assert names == [
            ("Fixture Grotesk", "Black"),
            ("Fixture Grotesk", "Bold Italic"),
            ("Fixture Grotesk", "Regular"),
            ("Fixture Grotesk", "SemiBold"),
        ]
        assert all(e.names_deduced for e in catalog.entries)


def test_deduced_entries_keep_their_evidence(fixture_site):
    with scan(f"{fixture_site}/stripped-names.html") as catalog:
        featured = next(e for e in catalog.entries if e.names.style == "SemiBold")
        assert featured.face is not None and featured.face.family == "featured"
        assert featured.own_names is not None and featured.own_names.postscript == "?"
