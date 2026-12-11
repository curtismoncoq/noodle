# msyf

Grab, preview and save the fonts a website loads.

```sh
msyf <url> [--out DIR] [--headed]
```

msyf opens the page in headless Google Chrome, captures every font it loads,
and opens a local preview page. Click **Save** to write the fonts as native
`.ttf`/`.otf` into `--out` (default `~/Downloads`), inside a `<domain>/`
folder. Ctrl-C cancels without saving.

## Install

Requires [uv](https://docs.astral.sh/uv/) and Google Chrome.

```sh
uv tool install -e .     # puts `msyf` on your PATH; local edits apply immediately
```

Without Chrome, run `uv run playwright install chromium`.

## Develop

```sh
uv sync                  # create .venv with dev dependencies
uv run pytest            # tests (they drive headless Chrome)
uv run mypy              # type check
uv run msyf <url>        # run from the checkout
```

### Layout

`scan(url, headed=False) -> Catalog` and
`save(catalog, selection, edits, format, dest) -> list[Path]` (exported from
`msyf`) are the core API and the only tested interface. Everything else is a
thin adapter.

| Module | Role |
| --- | --- |
| `src/msyf/capture.py` | Drive Chrome with Playwright and collect font responses |
| `src/msyf/catalog.py` | `Catalog` / `Entry` / `Names`; parse captured bytes with fontTools |
| `src/msyf/scan.py` | `scan()`: capture, then build the catalog |
| `src/msyf/save.py` | `save()`: convert, name and write files |
| `src/msyf/edits.py` | Apply `save` edits: derived names (IDs 1/2/4/6/16/17) and metadata fields |
| `src/msyf/config.py` | Resolve destination and default format |
| `src/msyf/server.py` | Preview HTTP server (`/`, `/api/fonts`, `/fonts/<id>`, `/api/save`) |
| `src/msyf/static/index.html` | Preview page (vanilla HTML/JS, no build step) |
| `src/msyf/cli.py` | `msyf` console entry point |

### Tests

Tests live in `tests/` and use the session-scoped `fixture_site` fixture
(`tests/conftest.py`). It serves `tests/fixtures/site/` from a temp directory,
with `tests/fixtures/fonts/` mounted at `/fonts/`, and yields the base URL.
Fixture fonts must be open-licensed and checked in with their license file.
