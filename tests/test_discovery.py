from noodle import scan


def test_scan_captures_font_injected_by_js(fixture_site):
    with scan(f"{fixture_site}/discovery.html") as catalog:
        urls = [u for e in catalog.entries for u in e.source_urls]
    assert f"{fixture_site}/fonts/Inter-Injected.woff2" in urls


def test_scan_captures_font_loaded_only_after_scrolling(fixture_site):
    with scan(f"{fixture_site}/discovery.html") as catalog:
        urls = [u for e in catalog.entries for u in e.source_urls]
    assert f"{fixture_site}/fonts/Inter-Lazy.woff2" in urls


def test_scan_captures_font_inlined_as_data_uri_in_css(fixture_site):
    with scan(f"{fixture_site}/discovery.html") as catalog:
        inline = [e for e in catalog.entries if e.source_urls[0].startswith("data:")]
        assert len(inline) == 1
        assert inline[0].source_urls[0].startswith("data:font/woff2;base64,")
        assert inline[0].error is None
        assert inline[0].names.family == "Inter"
        assert inline[0].open_font().getBestCmap().keys() >= {ord("a"), ord("z")}
