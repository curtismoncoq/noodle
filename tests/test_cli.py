"""The command line: arguments, and the prompts when run with none."""

import os
import signal
import subprocess
import sys

import pytest

from noodle import cli
from noodle.catalog import Catalog
from noodle.errors import BrowserNotFound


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


@pytest.fixture
def no_browser(monkeypatch, tmp_path):
    """scan() finds no browser until install_browser() has run."""
    state = {"installed": False, "scans": 0}

    def fake_scan(url, headed=False):
        state["scans"] += 1
        if not state["installed"]:
            raise BrowserNotFound("No Chromium browser found.")
        return Catalog(url=url, entries=[], tempdir=tmp_path / "catalog")

    monkeypatch.setattr(cli, "scan", fake_scan)
    monkeypatch.setattr(cli.capture, "install_browser", lambda: state.update(installed=True))
    monkeypatch.setenv("HOME", str(tmp_path))
    return state


def test_missing_browser_is_downloaded_after_asking(monkeypatch, no_browser):
    _answers(monkeypatch, "")  # Enter accepts the download

    assert cli.main(["example.com"]) == 0
    assert no_browser == {"installed": True, "scans": 2}


def test_missing_browser_declined_exits_with_the_install_command(monkeypatch, no_browser, capsys):
    _answers(monkeypatch, "n")

    assert cli.main(["example.com"]) == 1
    assert not no_browser["installed"]
    assert "No Chromium browser found" in capsys.readouterr().err


def test_missing_browser_without_a_terminal_does_not_ask(monkeypatch, no_browser):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)

    assert cli.main(["example.com"]) == 1
    assert not no_browser["installed"]


def test_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert capsys.readouterr().out.startswith("noodle ")


# Runs the CLI as `--headed` does, up to its prompt, without needing a display.
_HEADED_CLI = """
import signal, sys
from noodle import capture, cli
signal.signal(signal.SIGINT, signal.default_int_handler)  # ignored when run in the background
launch = capture._launch
if sys.argv[2] == "own profile":  # how Ardia is launched
    capture._launch = lambda p, headed, scratch: p.chromium.launch_persistent_context(scratch, channel="chrome")
else:
    capture._launch = lambda p, headed, scratch: launch(p, False, scratch)
sys.exit(cli.main([sys.argv[1], "--headed"]))
"""


@pytest.mark.parametrize("mode", ["normal", "own profile"])
def test_ctrl_c_at_the_headed_prompt_prints_only_that_it_was_cancelled(fixture_site, mode):
    process = subprocess.Popen(
        [sys.executable, "-c", _HEADED_CLI, f"{fixture_site}/index.html", mode],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
    )
    try:
        output = b""
        while b"press Enter" not in output:
            chunk = os.read(process.stdout.fileno(), 4096)
            assert chunk, process.stderr.read().decode()
            output += chunk
        # Ctrl-C in a terminal also reaches Playwright's driver, so signal the whole group.
        os.killpg(process.pid, signal.SIGINT)
        _, err = process.communicate(timeout=30)
    finally:
        process.kill()

    assert process.returncode == 130
    assert err.decode().strip() == "Cancelled; nothing saved."
