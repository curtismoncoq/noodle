"""Unicode-range subsets of one face: grouped on scan, merged on save."""

import pytest
from fontTools.ttLib import TTFont

from noodle import NoodleWarning, save, scan
from conftest import FIXTURES

SUBSETS = ["A", "B", "C"]


def test_scan_groups_unicode_range_subsets_into_one_entry(fixture_site):
    with scan(f"{fixture_site}/subsets.html") as catalog:
        assert len(catalog.entries) == 1
        entry = catalog.entries[0]
        assert sorted(entry.source_urls) == [
            f"{fixture_site}/fonts/Inter-Regular-subset-{n}.woff2" for n in SUBSETS
        ]
        assert entry.names.family == "Inter"
        assert entry.names.style == "Regular"
        assert entry.error is None
        # The glyph table previews the group's combined coverage.
        assert [b.name for b in entry.blocks] == ["Basic Latin"]
        assert entry.blocks[0].code_points == list(range(0x20, 0x7F))


def _cmap_union(*fonts: TTFont) -> set[int]:
    return set().union(*(f.getBestCmap() for f in fonts))


def test_save_merges_subset_group_into_one_font_covering_their_union(fixture_site, tmp_path):
    subsets = [TTFont(FIXTURES / "fonts" / f"Inter-Regular-subset-{n}.woff2") for n in SUBSETS]

    with scan(f"{fixture_site}/subsets.html") as catalog:
        ids = [e.id for e in catalog.entries]
        paths = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert paths == [tmp_path / "Inter" / "Inter-Regular.ttf"]
    merged = TTFont(paths[0])
    assert set(merged.getBestCmap()) == _cmap_union(*subsets)
    assert set(merged.getBestCmap()) == set(range(0x20, 0x7F))
    assert merged["name"].getDebugName(1) == "Inter"


def test_save_falls_back_to_separate_subset_files_when_merge_fails(
    fixture_site, tmp_path, monkeypatch
):
    def broken_merge(self, fonts):
        raise ValueError("merge exploded")

    monkeypatch.setattr("fontTools.merge.Merger.merge", broken_merge)

    with scan(f"{fixture_site}/subsets.html") as catalog:
        ids = [e.id for e in catalog.entries]
        with pytest.warns(NoodleWarning, match="merge exploded"):
            paths = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert paths == [
        tmp_path / "Inter" / "Inter-Regular.ttf",
        tmp_path / "Inter" / "Inter-Regular-2.ttf",
        tmp_path / "Inter" / "Inter-Regular-3.ttf",
    ]
    saved = [TTFont(p) for p in paths]
    subsets = [TTFont(FIXTURES / "fonts" / f"Inter-Regular-subset-{n}.woff2") for n in SUBSETS]
    assert sorted(len(f.getBestCmap()) for f in saved) == sorted(
        len(f.getBestCmap()) for f in subsets
    )
    assert _cmap_union(*saved) == _cmap_union(*subsets)


def test_variable_subsets_are_saved_separately_and_stay_variable(fixture_site, tmp_path):
    with scan(f"{fixture_site}/variable-subsets.html") as catalog:
        [entry] = catalog.entries
        assert len(entry.subsets) == 2
        with pytest.warns(NoodleWarning):
            paths = save(catalog, selection=[entry.id], edits={}, format="desktop", dest=tmp_path)

    assert len(paths) == 2
    assert all("fvar" in TTFont(p) for p in paths)


def test_a_partial_copy_of_a_captured_face_folds_into_it(fixture_site):
    with scan(f"{fixture_site}/partial-copies.html") as catalog:
        [entry] = catalog.entries
        assert entry.source_urls == [
            f"{fixture_site}/fonts/InterVariable.woff2",
            f"{fixture_site}/fonts/InterVariable-subset-A.woff2",
        ]
        assert len(entry.blocks[0].code_points) == 95
