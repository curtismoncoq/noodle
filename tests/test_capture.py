"""Capture edge cases: caching, redirects, sniffing, odd CSS and pages."""

from msyf import scan


def test_font_served_from_browser_cache_is_still_captured(fixture_site):
    with scan(f"{fixture_site}/reload.html") as catalog:
        urls = [u for e in catalog.entries for u in e.source_urls]
    assert urls == [f"{fixture_site}/fonts/Inter-Regular.woff2"]


def test_font_loaded_through_a_redirect_keeps_its_font_face_rule(fixture_site):
    # Subsets are grouped only when each one's @font-face unicode-range is known.
    with scan(f"{fixture_site}/redirect.html") as catalog:
        [entry] = catalog.entries
        assert len(entry.subsets) == 3


def test_font_fetched_from_an_extensionless_octet_stream_url_is_captured(fixture_site):
    with scan(f"{fixture_site}/opaque.html") as catalog:
        [entry] = catalog.entries
        assert entry.source_urls == [f"{fixture_site}/opaque"]
        assert entry.names.family == "Inter"


def test_font_face_src_written_as_uppercase_url_is_matched(fixture_site):
    with scan(f"{fixture_site}/uppercase-url.html") as catalog:
        [entry] = catalog.entries
        assert len(entry.subsets) == 3
