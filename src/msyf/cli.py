"""Command-line entry point: `msyf <url> [--out DIR] [--headed]`."""

import argparse
import io
import sys
import webbrowser

from .config import DEFAULT_FORMAT, resolve_dest
from .errors import MsyfError
from .scan import scan
from .server import PreviewServer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="msyf", description="Grab a website's fonts.")
    parser.add_argument("url")
    parser.add_argument("--out", help="folder to save into (default ~/Downloads)")
    parser.add_argument("--headed", action="store_true", help="show the browser")
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)  # progress shows up when piped

    catalog = None
    try:
        print(f"Scanning {args.url} …")
        catalog = scan(args.url, headed=args.headed)
        print(f"Found {len(catalog.entries)} font(s).")
        if not catalog.entries:
            return 0
        server = PreviewServer(catalog, resolve_dest(args.url, args.out), DEFAULT_FORMAT)
        server.start()
        try:
            print(f"Preview: {server.url}  (Ctrl-C to cancel)")
            webbrowser.open(server.url)
            server.saved.wait()
        finally:
            server.stop()
        for warning in server.saved_warnings:
            print(f"msyf: warning: {warning}", file=sys.stderr)
        for path in server.saved_paths:
            print(path)
        return 0
    except KeyboardInterrupt:
        print("\nCancelled; nothing saved.", file=sys.stderr)
        return 130
    except MsyfError as e:
        print(f"msyf: {e}", file=sys.stderr)
        return 1
    finally:
        if catalog is not None:
            catalog.close()


if __name__ == "__main__":
    sys.exit(main())
