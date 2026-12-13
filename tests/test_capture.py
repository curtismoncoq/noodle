"""Capture edge cases: caching, redirects, sniffing, odd CSS and pages."""

import sys

import pytest
from playwright.sync_api import Error as PlaywrightError

from noodle import NoodleError, capture, scan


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


def test_missing_chrome_hint_prints_a_runnable_install_command(fixture_site, monkeypatch):
    from playwright.sync_api import BrowserType, Error

    def not_installed(self, **kwargs):
        raise Error("Executable doesn't exist")

    monkeypatch.setattr(BrowserType, "launch", not_installed)
    monkeypatch.setattr(sys, "executable", "/Applications/My Tools/python3")

    with pytest.raises(NoodleError) as excinfo:
        scan(f"{fixture_site}/index.html")

    assert "'/Applications/My Tools/python3' -m playwright install chromium" in str(excinfo.value)


def test_page_without_a_body_is_scanned(fixture_site):
    with scan(f"{fixture_site}/no-body.svg") as catalog:
        [entry] = catalog.entries
        assert entry.names.family == "Inter"


def test_json_body_true_is_not_captured_as_a_font(fixture_site):
    with scan(f"{fixture_site}/json-true.html") as catalog:
        assert catalog.entries == []


class _FakeChromium:
    """Records launch attempts; only `works` launches."""

    def __init__(self, works):
        self.works = works
        self.tried = []

    def launch(self, headless, **options):
        self.tried.append(options)
        if options == self.works:
            return "browser"
        raise PlaywrightError("not installed")


def _fake_playwright(works):
    class P:
        chromium = _FakeChromium(works)
    return P


def test_launch_falls_back_from_chrome_to_other_chromium_browsers(monkeypatch):
    monkeypatch.setattr(capture, "_other_browsers", lambda: ["/Apps/Brave"])
    p = _fake_playwright({"executable_path": "/Apps/Brave"})

    assert capture._launch(p, headed=False) == "browser"
    assert p.chromium.tried == [{"channel": "chrome"}, {"channel": "msedge"}, {"executable_path": "/Apps/Brave"}]


def test_launch_falls_back_to_playwrights_chromium_last(monkeypatch):
    monkeypatch.setattr(capture, "_other_browsers", lambda: [])
    p = _fake_playwright({})

    assert capture._launch(p, headed=False) == "browser"

