# noodle

Grab, preview and save the fonts a website loads.

```sh
noodle <url> [--out DIR] [--headed]
noodle                    # asks for the website, whether to show the browser, and where to save
```

`https://` is added when the address has no scheme, so `noodle example.com` works.

noodle opens the page in headless Google Chrome, waits for the network to go
idle, scrolls to the bottom and waits again, then captures every font it
loaded (including JS-injected and `data:` URI fonts) and opens a local preview
page. It lists one row per family (as a list or a grid, with search and
filters); click a family to open its page, with **Specimen** (samples, styles,
name editing), **License** (metadata, license, embedding) and **Glyphs** (every
mapped character) tabs. `--headed` shows the browser and waits for Enter, so you can get past
cookie walls or logins first. Add the families you want to the selection with
**Get font** on their page (unreadable fonts, which have no page, with **+**), then open the bag, pick **Desktop** (native
`.ttf`/`.otf`) or **Web** (WOFF2) and click **Download all** to write them into
`--out` (default: config `out_dir`, else `~/Downloads`), inside a `<domain>/`
folder. **Cancel without saving** (or Ctrl-C) quits without saving. Fonts whose internal names are junk get
names from their `@font-face` rule and URL.

## Config

`~/.config/noodle/config.toml` is optional:

```toml
out_dir = "~/Fonts"   # used when --out isn't given (default ~/Downloads)
format = "web"        # "desktop" (default) or "web": where the Save toggle starts
```

## Install

Requires [uv](https://docs.astral.sh/uv/) and Google Chrome.

```sh
uv tool install -e .     # puts `noodle` on your PATH; local edits apply immediately
```

Without Chrome, run `uv run playwright install chromium`; noodle falls back to it.

## Develop

```sh
uv sync                  # create .venv with dev dependencies
uv run pytest            # tests (they drive headless Chrome)
uv run mypy              # type check
uv run noodle <url>        # run from the checkout
```

### Layout

`scan(url, headed=False) -> Catalog` and
`save(catalog, selection, edits, format, dest) -> list[Path]` (exported from
`noodle`) are the core API and the only tested interface. Everything else is a
thin adapter.

| Module | Role |
| --- | --- |
| `src/noodle/capture.py` | Drive Chrome with Playwright; collect font responses and the `@font-face` rules that declared them |
| `src/noodle/catalog.py` | `Catalog` / `Entry` / `Names`; parse captured bytes with fontTools; group unicode-range subsets |
| `src/noodle/scan.py` | `scan()`: capture, then build the catalog |
| `src/noodle/save.py` | `save()`: merge subset groups, convert, name and write files |
| `src/noodle/edits.py` | Apply `save` edits: derived names (IDs 1/2/4/6/16/17), metadata and license fields, embedding flag (`fs_type`) |
| `src/noodle/config.py` | Resolve destination and default format |
| `src/noodle/server.py` | Preview HTTP server (`/`, `/api/fonts`, `/fonts/<id>`, `/api/save`) |
| `src/noodle/static/index.html` | Preview page (vanilla HTML/JS, no build step) |
| `src/noodle/cli.py` | `noodle` console entry point |

### Tests

Tests live in `tests/` and use the session-scoped `fixture_site` fixture
(`tests/conftest.py`). It serves `tests/fixtures/site/` from a temp directory,
with `tests/fixtures/fonts/` mounted at `/fonts/`, and yields the base URL.
Fixture fonts must be open-licensed and checked in with their license file.
