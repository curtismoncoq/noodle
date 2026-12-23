<div align="center">

# Noodle—grab the fonts a website loads

<p><a href="https://github.com/curtismoncoq/noodle/blob/main/docs/images/noodle.svg"><img title="Noodle logo" src="https://github.com/curtismoncoq/noodle/raw/main/docs/images/noodle.svg" width="320" height="320" alt="A bowl of noodles"></a></p>

[![PyPI](https://img.shields.io/pypi/v/noodle-fonts?color=e05d44)](https://pypi.org/project/noodle-fonts/)
[![CI](https://github.com/curtismoncoq/noodle/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/curtismoncoq/noodle/actions/workflows/ci.yml)<br>
[![License](https://img.shields.io/badge/license-MIT-4c1)](https://github.com/curtismoncoq/noodle/blob/main/LICENSE)
[![Python](https://img.shields.io/pypi/pyversions/noodle-fonts?color=3776ab)](https://pypi.org/project/noodle-fonts/)

**[Installation](#installation)** &nbsp;&nbsp;&bull;&nbsp;&nbsp;
**[Getting Started](#getting-started)** &nbsp;&nbsp;&bull;&nbsp;&nbsp;
**[Features](#features)** &nbsp;&nbsp;&bull;&nbsp;&nbsp;
**[How It Works](https://github.com/curtismoncoq/noodle/blob/main/docs/how-it-works.md)** &nbsp;&nbsp;&bull;&nbsp;&nbsp;
**[Contributing](https://github.com/curtismoncoq/noodle/blob/main/docs/contributing.md)**

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/list-dark.jpg">
  <img src="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/list-light.jpg" alt="The Noodle Fonts page listing the families a website loaded">
</picture>

## Introduction

noodle opens a website in Google Chrome, collects every font it loads,
including fonts injected by JavaScript and `data:` URIs, and opens
**Noodle Fonts**, a local page styled after Google Fonts. There you can browse
the families, try them out, fix their names and save the ones you want as
desktop (`.ttf`/`.otf`) or web (WOFF2) files.

Websites often serve fonts split into subsets, renamed, stripped of their
names or with each style in its own family. noodle merges the subsets back
together and works out sensible family and style names, so what you save
installs cleanly.

## Installation

```sh
brew install curtismoncoq/tools/noodle
```

Use the full name: plain `brew install noodle` installs a different tool.

Or, without Homebrew:

```sh
uv tool install noodle-fonts     # or: pipx install noodle-fonts
```

Either way puts `noodle` on your PATH. The second needs Python 3.12 or later,
which [uv](https://docs.astral.sh/uv/) downloads for you if it's missing.

noodle drives Google Chrome, or another Chromium browser if Chrome isn't
installed: Edge, Brave, Chromium, Vivaldi, Ardia or Dia. With none of them, the
first run offers to download Chromium for noodle (once).

## Getting started

Run `noodle` with no arguments and it asks for the website, whether to show the
browser first and where to save:

<img src="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/cli.png" width="720" alt="noodle asking for a website, whether to show the browser and where to save">

Or pass everything at once:

```sh
noodle <url> [--out DIR] [--headed]
```

- `https://` is added when the address has no scheme, so `noodle example.com` works.
- `--headed` shows the browser and waits for Enter, so you can get past cookie
  walls or logins first. On a Mac it opens your default browser if that's one of
  the above (except Dia). It always starts logged out, with a blank profile.
- `--out` sets where fonts are saved (default: config `out_dir`, else
  `~/Downloads`). They go in a folder named after the site, with one
  subfolder per family.

On the page, add the families you want with **Get font**, open the bag, pick
**Desktop** or **Web** and click **Download all**. **Cancel without saving**
(or Ctrl-C) quits without writing anything.

## Features

### Capture everything

noodle waits for the network to go idle, scrolls to the bottom and waits again,
so lazily loaded fonts are caught too. It records the `@font-face` rule behind
each file, which helps it name fonts whose own names are missing.

### Specimen and type tester

Each family has a specimen page with an editable type tester, size samples and
a list of styles. Variable fonts get a **Variable Axes** panel with sliders, an
Italic toggle and named-weight styles.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/specimen-dark.jpg">
  <img src="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/specimen-light.jpg" alt="The specimen page of a variable font, with the type tester and Variable Axes panel">
</picture>

### Glyphs, license and metadata

The **Glyphs** tab shows every mapped character. The **License** tab shows the
font's metadata, license and embedding permissions, and lets you edit them
before saving, or clear every field at once.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/glyphs-dark.jpg">
  <img src="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/glyphs-light.jpg" alt="The Glyphs tab">
</picture>

### Names that make sense

When a font's internal names are junk, noodle deduces them from its
`@font-face` rule and URL, voting across the whole family. The **Debug** page
shows the evidence for every font and lets you regroup fonts into families and
rename styles by hand.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/debug-dark.jpg">
  <img src="https://raw.githubusercontent.com/curtismoncoq/noodle/main/docs/images/debug-light.jpg" alt="The Debug page, showing each font's names, @font-face rule and file">
</picture>

### Clean files

Subsets are merged back into one file, and every name record is rewritten from
the family and style you settled on, so the fonts install as one family.
Each family is saved in its own subfolder.

## Configuration

`~/.config/noodle/config.toml` is optional:

```toml
out_dir = "~/Fonts"   # used when --out isn't given (default ~/Downloads)
format = "web"        # "desktop" (default) or "web": where the Save toggle starts
```

## Status

noodle is a personal project and still experimental. It works well on the
sites it has been tried on, but naming is heuristic and some fonts will need a
fix on the Debug page. Only save fonts you are allowed to use: check each
font's license on its **License** tab.

## Contributing

See [docs/contributing.md](https://github.com/curtismoncoq/noodle/blob/main/docs/contributing.md) for setup, the project layout
and how tests work, and [docs/how-it-works.md](https://github.com/curtismoncoq/noodle/blob/main/docs/how-it-works.md) for the
pipeline from capture to saved file.

## License

noodle is released under the [MIT License](https://github.com/curtismoncoq/noodle/blob/main/LICENSE). Fonts you save keep their
own licenses. The preview page's own fonts are modified copies of Google Sans Flex
(SIL OFL 1.1) and Material Symbols (Apache 2.0); see
[their sources and licenses](https://github.com/curtismoncoq/noodle/blob/main/src/noodle/static/fonts/README.md).
