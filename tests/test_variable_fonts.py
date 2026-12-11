import pytest
from fontTools.ttLib import TTFont

from noodle import save, scan
from noodle.catalog import Axis

INTER_AXES = [
    Axis(tag="opsz", min=14.0, default=14.0, max=32.0),
    Axis(tag="wght", min=100.0, default=400.0, max=900.0),
]


def test_scan_lists_variable_axes(fixture_site):
    with scan(f"{fixture_site}/variable.html") as catalog:
        [entry] = catalog.entries
        assert entry.axes == INTER_AXES


def test_scan_lists_no_axes_for_static_font(fixture_site):
    with scan(f"{fixture_site}/index.html") as catalog:
        [entry] = catalog.entries
        assert entry.axes == []


@pytest.mark.parametrize("format, flavor", [("desktop", None), ("web", "woff2")])
def test_save_keeps_variable_font_variable(fixture_site, tmp_path, format, flavor):
    with scan(f"{fixture_site}/variable.html") as catalog:
        ids = [e.id for e in catalog.entries]
        [path] = save(catalog, selection=ids, edits={}, format=format, dest=tmp_path)

    font = TTFont(path)
    assert font.flavor == flavor
    assert "gvar" in font  # glyph variations survive, not just the axis list
    axes = [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes]
    assert axes == [(a.tag, a.min, a.default, a.max) for a in INTER_AXES]
