"""The command line: arguments, and the prompts when run with none."""

import pytest

from noodle import cli
from noodle.catalog import Catalog


@pytest.fixture
def scanned(monkeypatch, tmp_path):
    """Stub out the browser: record scan() calls and find no fonts."""
    calls = []

    def fake_scan(url, headed=False):
        calls.append((url, headed))
        return Catalog(url=url, entries=[], tempdir=tmp_path / "catalog")

    monkeypatch.setattr(cli, "scan", fake_scan)
    monkeypatch.setenv("HOME", str(tmp_path))  # no user config
    return calls


def _answers(monkeypatch, *answers):
    replies = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(replies))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)


@pytest.mark.parametrize(("text", "url"), [
    ("example.com", "https://example.com"),
    ("  example.com/fonts ", "https://example.com/fonts"),
    ("http://localhost:8000/", "http://localhost:8000/"),
    ("", None),
    ("ftp://example.com", None),
    ("https://", None),
])
def test_normalize_url(text, url):
    assert cli.normalize_url(text) == url


def test_no_arguments_asks_for_site_browser_and_folder(monkeypatch, scanned, tmp_path, capsys):
    _answers(monkeypatch, "", "example.com", "y", str(tmp_path / "Fonts"))

    assert cli.main([]) == 0

    assert scanned == [("https://example.com", True)]
    out = capsys.readouterr().out
    assert "Type a web address" in out  # the empty answer was asked again
    assert "saved in ~/Fonts/example.com" in out  # HOME is tmp_path


def test_prompt_defaults_keep_headless_and_default_folder(monkeypatch, scanned, capsys):
    _answers(monkeypatch, "example.com", "", "")

    assert cli.main([]) == 0

    assert scanned == [("https://example.com", False)]
    assert "saved in ~/Downloads/example.com" in capsys.readouterr().out


def test_ctrl_d_at_a_prompt_cancels(monkeypatch, scanned):
    def eof(prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)

    assert cli.main([]) == 130
    assert scanned == []


def test_no_arguments_without_a_terminal_is_a_usage_error(monkeypatch, scanned):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)

    with pytest.raises(SystemExit) as exit:
        cli.main([])

    assert exit.value.code == 2
    assert scanned == []


def test_url_argument_gets_https_added(scanned):
    assert cli.main(["example.com"]) == 0
    assert scanned == [("https://example.com", False)]


class _Tty:
    def isatty(self):
        return True


def test_colour_only_on_a_terminal_without_no_color(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    assert cli._paint("hi", cli.GREEN, stream=_Tty()) == "\x1b[32mhi\x1b[0m"
    monkeypatch.setenv("NO_COLOR", "1")
    assert cli._paint("hi", cli.GREEN, stream=_Tty()) == "hi"


def test_piped_output_has_no_escape_codes(monkeypatch, scanned, capsys):
    _answers(monkeypatch, "example.com", "", "")
    cli.main([])
    assert "\x1b[" not in capsys.readouterr().out
