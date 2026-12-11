"""Entries report weight and italic, so the page can order a family's styles."""

from noodle import scan


def test_scan_reports_weight_and_italic(fixture_site):
    with scan(f"{fixture_site}/index.html") as catalog:
        [entry] = catalog.entries
        assert (entry.weight, entry.italic) == (400, False)
    with scan(f"{fixture_site}/cff.html") as catalog:
        [entry] = catalog.entries
        assert (entry.weight, entry.italic) == (700, False)


def test_subset_group_takes_weight_from_its_members(fixture_site):
    with scan(f"{fixture_site}/subsets.html") as catalog:
        [entry] = catalog.entries
        assert (entry.weight, entry.italic) == (400, False)
