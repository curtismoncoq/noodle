# Contributing

## Setup

You need [uv](https://docs.astral.sh/uv/) and Google Chrome (the tests use it).

```sh
uv sync                  # create .venv with dev dependencies
uv run noodle <url>      # run from the checkout
uv tool install -e .     # optional: put an editable `noodle` on your PATH
```

## Checks

Run both before opening a pull request. CI runs the same commands.

```sh
uv run pytest            # tests (they drive headless Chrome)
uv run mypy              # type check
```

The preview page has no build step. After editing its script, a quick syntax
check is to extract the `<script>` from `src/noodle/static/index.html` to a
`.mjs` file and run `node --check` on it.

## Layout

`scan(url, headed=False) -> Catalog` and
`save(catalog, selection, edits, format, dest) -> list[Path]` (exported from
`noodle`) are the core API and the only tested interface. Everything else is a
thin adapter. [How it works](how-it-works.md) walks through the pipeline.

| Module | Role |
| --- | --- |
| `src/noodle/capture.py` | Find a Chromium browser and drive it with Playwright; collect font responses and the `@font-face` rules that declared them |
| `src/noodle/catalog.py` | `Catalog` / `Entry` / `Names`; parse captured bytes with fontTools; group unicode-range subsets; deduce missing names |
| `src/noodle/merge.py` | Merge static and TrueType variable-font subsets (`fvar`, `avar`, `STAT`, `MVAR`, `gvar`, `HVAR`, `VVAR`, `GDEF.VarStore`, `FeatureVariations`) |
| `src/noodle/scan.py` | `scan()`: capture, then build the catalog |
| `src/noodle/save.py` | `save()`: merge subset groups, convert, name and write files |
| `src/noodle/edits.py` | Apply `save` edits: derived names (IDs 1/2/4/6/16/17), metadata and license fields, embedding flag (`fs_type`) |
| `src/noodle/config.py` | Resolve destination and default format |
| `src/noodle/server.py` | Preview HTTP server (`/`, `/api/fonts`, `/fonts/<id>`, `/api/save`) |
| `src/noodle/static/index.html` | Preview page (vanilla HTML/JS, no build step) |
| `src/noodle/cli.py` | `noodle` console entry point and interactive prompts |

## Tests

Tests live in `tests/` and use the session-scoped `fixture_site` fixture
(`tests/conftest.py`). It serves `tests/fixtures/site/` from a temp directory,
with `tests/fixtures/fonts/` mounted at `/fonts/`, and yields the base URL. No
test touches the internet.

Fixture fonts must be open-licensed and checked in with their license file;
`tests/fixtures/fonts/README.md` lists where each one comes from.

## Pull requests

- Keep each pull request to one change, and describe what a user would notice.
- Add a line to the `Unreleased` section of [CHANGELOG.md](../CHANGELOG.md) for
  anything user-visible.
- Add or update tests for behaviour changes.
- Update the README or these docs when usage changes.

## Releasing

The version lives in `pyproject.toml`. Pushing a `v*` tag runs
`.github/workflows/release.yml`, which checks that the tag matches that version
and that `CHANGELOG.md` has a section for it, runs the checks, builds, smoke-tests
the wheel, publishes to [PyPI](https://pypi.org/project/noodle-fonts/) and
creates a GitHub release from the changelog section.

1. In a pull request, set `version` in `pyproject.toml` (e.g. `0.2.0`), run
   `uv lock`, and rename the changelog's `Unreleased` section to
   `[0.2.0] - YYYY-MM-DD` with a fresh empty `Unreleased` above it (update the
   compare links at the bottom too).
2. After it merges, tag `main` and push: `git tag v0.2.0 && git push origin v0.2.0`.
3. Approve the `pypi` deployment on the workflow run.

PyPI never accepts the same version twice, even after deleting it: a broken
release is fixed by releasing the next patch version.

### One-time setup

- On PyPI, add a [pending trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
  for project `noodle-fonts`: owner `curtismoncoq`, repository `noodle`,
  workflow `release.yml`, environment `pypi`. No API token is needed.
- On GitHub, create the `pypi` environment (Settings → Environments) and add
  yourself as a required reviewer, so nothing publishes without your approval.
