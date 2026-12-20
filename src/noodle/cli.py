"""Command-line entry point: `noodle <url> [--out DIR] [--headed]`.

Run with no arguments in a terminal, it asks for the website, whether to show
the browser, and where to save.
"""

import argparse
import io
import logging
import os
import sys
import webbrowser
from importlib.metadata import version
from pathlib import Path
from urllib.parse import urlparse

from . import capture
from .config import resolve
from .errors import BrowserNotFound, NoodleError
from .scan import scan
from .server import PreviewServer


def normalize_url(text: str) -> str | None:
    """'example.com/fonts' -> 'https://example.com/fonts'; None if it isn't a web address."""
    text = text.strip()
    if text and "://" not in text:
        text = "https://" + text
    parts = urlparse(text)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return text


def _color(stream) -> bool:
    """ANSI colours only on a terminal, and not when NO_COLOR is set (no-color.org)."""
    return stream.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"


def _paint(text: str, *codes: str, stream=None) -> str:
    """Wrap `text` in SGR codes ("1" bold, "2" dim, "31"–"36" colours) if `stream` shows colour."""
    return f"\x1b[{';'.join(codes)}m{text}\x1b[0m" if _color(stream or sys.stdout) else text


BOLD, DIM, RED, GREEN, YELLOW, CYAN = "1", "2", "31", "32", "33", "36"


def _err(text: str) -> None:
    print(_paint(text, RED, stream=sys.stderr), file=sys.stderr)


def _warn(text: str) -> None:
    print(_paint(text, YELLOW, stream=sys.stderr), file=sys.stderr)


def _prompt(question: str, default: str | None = None, hint: str = "") -> str:
    """Ask one question. The `default` (what Enter picks) is highlighted in the hint."""
    parts = [hint] if hint else []
    if default is not None:
        parts.append(_paint("Enter for ", DIM) + _paint(default, BOLD, CYAN))
    note = _paint("(", DIM) + _paint(", ", DIM).join(parts) + _paint(")", DIM) if parts else ""
    return input(f"{_paint('?', BOLD, CYAN)} {_paint(question, BOLD)} {note} {_paint('›', DIM)} ")


def _answered(question: str, value: str) -> None:
    """Replace the prompt line with the value actually used, so a default shows as chosen."""
    if _color(sys.stdout):
        print("\x1b[1F\x1b[2K", end="")  # back up over the line input() just echoed
        print(f"{_paint('✔', GREEN)} {_paint(question, BOLD)} {_paint(value, CYAN)}")


def _home(path: Path) -> str:
    """'/Users/me/Downloads' -> '~/Downloads'."""
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def _ask(args: argparse.Namespace) -> str:
    """Ask for the website (returned), whether to show the browser and where to save
    (set on `args`). Raises EOFError or KeyboardInterrupt to cancel."""
    print(f"{_paint('noodle', BOLD)} {_paint('grab the fonts a website loads', DIM)}\n")
    while True:
        url = normalize_url(_prompt("Website", hint=_paint("e.g. example.com", DIM)))
        if url:
            break
        print(_paint("  Type a web address, like example.com or https://example.com/fonts.", YELLOW))
    _answered("Website", url)
    answer = _prompt("Show the browser first, to get past cookie banners or logins?", "No", _paint("y/n", DIM))
    args.headed = answer.strip().lower() in ("y", "yes")
    _answered("Show the browser first?", "Yes" if args.headed else "No")
    dest = resolve(url).dest
    answer = _prompt("Save into", _home(dest), _paint("a folder; the site's folder goes inside", DIM)).strip()
    if answer:
        args.out = answer
    final = _home(resolve(url, args.out).dest)
    _answered("Save into", final)
    print(f"\nFonts will be saved in {_paint(final, BOLD)}.\n")
    return url


def _scan(url: str, headed: bool):
    """scan(), offering to download Chromium first if no Chromium browser is installed."""
    try:
        return scan(url, headed=headed)
    except BrowserNotFound:
        if not sys.stdin.isatty():
            raise
        _warn("No Chromium browser found (Chrome, Edge, Brave, Chromium…).")
        try:
            answer = _prompt("Download Chromium for noodle now?", "Yes", _paint("y/n, one-time download", DIM))
        except EOFError:
            answer = "n"
        if answer.strip().lower() not in ("", "y", "yes"):
            raise
        capture.install_browser()
        return scan(url, headed=headed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="noodle", description="Grab a website's fonts. Run without arguments to be asked.")
    parser.add_argument("url", nargs="?", help="the page to grab fonts from; https:// is added if missing")
    parser.add_argument("--out", help="folder to save into (default: config out_dir, else ~/Downloads)")
    parser.add_argument("--headed", action="store_true", help="show the browser")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('noodle-fonts')}")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)  # progress shows up when piped
    if args.url is None:
        if not sys.stdin.isatty():
            parser.error("the following arguments are required: url")
        try:
            url = _ask(args)
        except (EOFError, KeyboardInterrupt):
            _warn("\nCancelled.")
            return 130
        except NoodleError as e:
            _err(f"noodle: {e}")
            return 1
    else:
        normalized = normalize_url(args.url)
        if normalized is None:
            parser.error(f"not a web address: {args.url}")
        url = normalized

    catalog = None
    try:
        settings = resolve(url, args.out)
        print(f"Loading {_paint(url, CYAN)} …")
        catalog = _scan(url, args.headed)
        if not catalog.entries:
            print(_paint(f"No fonts found on {url}; nothing to preview.", YELLOW))
            return 0
        print(_paint(f"Found {len(catalog.entries)} font(s).", GREEN))
        for entry in catalog.entries:
            if entry.error:
                _warn(f"Warning: could not parse {entry.source_urls[0]}: {entry.error}")
        server = PreviewServer(catalog, settings.dest, settings.format)
        server.start()
        try:
            print(f"Preview: {_paint(server.url, BOLD, '4')}  {_paint('(Ctrl-C to cancel)', DIM)}")
            webbrowser.open(server.url)
            server.saved.wait()
        finally:
            server.stop()
        if server.cancelled:
            _warn("Cancelled; nothing saved.")
            return 130
        for warning in server.saved_warnings:
            _warn(f"noodle: warning: {warning}")
        for path in server.saved_paths:
            print(path)
        return 0
    except KeyboardInterrupt:
        # Ctrl-C also stops Playwright's driver, which asyncio would report as an error on exit.
        logging.getLogger("asyncio").disabled = True
        _warn("\nCancelled; nothing saved.")
        return 130
    except NoodleError as e:
        _err(f"noodle: {e}")
        return 1
    finally:
        if catalog is not None:
            catalog.close()


if __name__ == "__main__":
    sys.exit(main())
