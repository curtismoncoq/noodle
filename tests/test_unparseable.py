from pathlib import Path

from noodle import save, scan

FONTS = Path(__file__).parent / "fixtures" / "fonts"


def test_unparseable_capture_stays_in_catalog_with_error_and_no_names_or_glyphs(fixture_site):
    with scan(f"{fixture_site}/unparseable.html") as catalog:
        broken = [e for e in catalog.entries if e.error]

        assert len(catalog.entries) == 2
        assert len(broken) == 1
        entry = broken[0]
        assert entry.source_urls == [f"{fixture_site}/fonts/Corrupt.woff2"]
        assert entry.error
        assert entry.names.family is None and entry.names.style is None
        assert entry.blocks == []


def test_raw_save_writes_original_bytes_named_from_url_basename(fixture_site, tmp_path):
    original = (FONTS / "Corrupt.woff2").read_bytes()
    with scan(f"{fixture_site}/unparseable.html") as catalog:
        broken = next(e for e in catalog.entries if e.error)
        paths = save(catalog, selection=[], edits={}, format="desktop", dest=tmp_path, raw=[broken.id])

    assert paths == [tmp_path / "Corrupt.woff2"]
    assert paths[0].read_bytes() == original


def test_raw_save_adds_suffix_on_collision(fixture_site, tmp_path):
    (tmp_path / "Corrupt.woff2").write_bytes(b"already here")
    with scan(f"{fixture_site}/unparseable.html") as catalog:
        broken = next(e for e in catalog.entries if e.error)
        paths = save(catalog, selection=[], edits={}, format="web", dest=tmp_path, raw=[broken.id])

    assert paths == [tmp_path / "Corrupt-2.woff2"]
    assert (tmp_path / "Corrupt.woff2").read_bytes() == b"already here"


def test_font_with_corrupt_table_is_kept_with_error_and_scan_continues(fixture_site):
    with scan(f"{fixture_site}/bad-cmap.html") as catalog:
        assert len(catalog.entries) == 2
        [broken] = [e for e in catalog.entries if e.error]
        assert broken.source_urls == [f"{fixture_site}/fonts/Inter-BadCmap.woff2"]
        assert "cmap" in broken.error
        assert broken.names.family is None
        assert broken.blocks == []
        assert broken.metadata.version is None


def test_raw_save_of_data_url_capture_is_named_from_entry_id_and_media_type(fixture_site, tmp_path):
    with scan(f"{fixture_site}/discovery.html") as catalog:
        inline = next(e for e in catalog.entries if e.source_urls[0].startswith("data:"))
        paths = save(catalog, selection=[], edits={}, format="desktop", dest=tmp_path, raw=[inline.id])
        expected = tmp_path / f"{inline.id}.woff2"
        data = inline.data

    assert paths == [expected]
    assert expected.read_bytes() == data
