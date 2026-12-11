"""Capture edge cases: caching, redirects, sniffing, odd CSS and pages."""

from msyf import scan


def test_font_served_from_browser_cache_is_still_captured(fixture_site):
    with scan(f"{fixture_site}/reload.html") as catalog:
        urls = [u for e in catalog.entries for u in e.source_urls]
    assert urls == [f"{fixture_site}/fonts/Inter-Regular.woff2"]
