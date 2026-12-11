"""Command-line entry point: `noodle <url> [--out DIR] [--headed]`.

Run with no arguments in a terminal, it asks for the website, whether to show
the browser, and where to save.
"""

import argparse
import io
import sys
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

from .config import resolve
from .errors import NoodleError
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


def _home(path: Path) -> str:
    """'/Users/me/Downloads' -> '~/Downloads'."""
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def _ask(args: argparse.Namespace) -> str:
    """Ask for the website (returned), whether to show the browser and where to save
    (set on `args`). Raises EOFError or KeyboardInterrupt to cancel."""
    print("noodle: grab the fonts a website loads.\n")
    while True:
        url = normalize_url(input("Website: "))
        if url:
            break
        print("  Type a web address, like example.com or https://example.com/fonts.")
    answer = input("Show the browser first, to get past cookie banners or logins? [y/N] ")
    args.headed = answer.strip().lower() in ("y", "yes")
    dest = resolve(url).dest
    domain = dest.name
    answer = input(f"Save into [{_home(dest.parent)}] (in a {domain} folder): ").strip()
    if answer:
        args.out = answer
    print(f"\nFonts will be saved in {_home(resolve(url, args.out).dest)}.\n")
    return url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="noodle", description="Grab a website's fonts. Run without arguments to be asked.")
    parser.add_argument("url", nargs="?", help="the page to grab fonts from; https:// is added if missing")
    parser.add_argument("--out", help="folder to save into (default: config out_dir, else ~/Downloads)")
    parser.add_argument("--headed", action="store_true", help="show the browser")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)  # progress shows up when piped
    if args.url is None:
        if not sys.stdin.isatty():
            parser.error("the following arguments are required: url")
        try:
            url = _ask(args)
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.", file=sys.stderr)
            return 130
        except NoodleError as e:
            print(f"noodle: {e}", file=sys.stderr)
            return 1
    else:
        normalized = normalize_url(args.url)
        if normalized is None:
            parser.error(f"not a web address: {args.url}")
        url = normalized

    catalog = None
    try:
        settings = resolve(url, args.out)
        print(f"Loading {url} …")
        catalog = scan(url, headed=args.headed)
        if not catalog.entries:
            print(f"No fonts found on {url}; nothing to preview.")
            return 0
        print(f"Found {len(catalog.entries)} font(s).")
        for entry in catalog.entries:
            if entry.error:
                print(f"Warning: could not parse {entry.source_urls[0]}: {entry.error}", file=sys.stderr)
        server = PreviewServer(catalog, settings.dest, settings.format)
        server.start()
        try:
            print(f"Preview: {server.url}  (Ctrl-C to cancel)")
            webbrowser.open(server.url)
            server.saved.wait()
        finally:
            server.stop()
        if server.cancelled:
            print("Cancelled; nothing saved.", file=sys.stderr)
            return 130
        for warning in server.saved_warnings:
            print(f"noodle: warning: {warning}", file=sys.stderr)
        for path in server.saved_paths:
            print(path)
        return 0
    except KeyboardInterrupt:
        print("\nCancelled; nothing saved.", file=sys.stderr)
        return 130
    except NoodleError as e:
        print(f"noodle: {e}", file=sys.stderr)
        return 1
    finally:
        if catalog is not None:
            catalog.close()


if __name__ == "__main__":
    sys.exit(main())
