# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-12-20

### Added

- On macOS, showing the browser (`--headed`) opens your default browser if
  noodle supports it.
- Ardia and Dia are supported. Dia is only used when the browser is hidden.

### Fixed

- Pressing Ctrl-C while the browser is open no longer prints a Playwright error.

### Removed

- Arc is no longer used.

## [0.2.0] - 2026-12-20

### Added

- MIT license, CI, contributing guide, issue and pull request templates.
- The preview page has a favicon: the Noodle mark.
- **Clear all fields** on the License tab empties every metadata and license
  field, so saved files carry none of them.
- TrueType variable-font unicode-range subsets now merge into a single variable
  font (preserving `fvar`, `avar`, `STAT`, `MVAR`, `gvar`, `HVAR`/`VVAR`,
  `GDEF.VarStore` and `FeatureVariations`) instead of saving as separate files.
- Published on PyPI as `noodle-fonts`: `uv tool install noodle-fonts` or
  `pipx install noodle-fonts` (the command is still `noodle`).
- Without Google Chrome, noodle uses Edge, Brave, Chromium, Vivaldi or Arc; with
  no Chromium browser at all, it offers to download Chromium on first run.
- `noodle --version`.

### Changed

- The preview page's icons now come from the open-licensed Material Symbols, and
  both of the page's fonts ship with their licenses.
- Saved fonts go in one subfolder per family, inside the site's folder.

## [0.1.0] - 2026-12-11

### Added

- `noodle <url>` captures every font a page loads in Chrome, including
  JavaScript-injected and `data:` URI fonts, then opens a local preview page.
- `noodle` with no arguments asks for the website, whether to show the browser
  and where to save, with coloured prompts and highlighted defaults.
- `https://` is added to addresses without a scheme.
- **Noodle Fonts** preview page styled after Google Fonts: a searchable,
  filterable family list (rows or grid), light and dark themes, Guide and FAQ
  pages.
- Specimen page with a block type tester, size samples and a styles list;
  variable fonts get a Variable Axes panel, an Italic toggle and named-weight
  styles.
- Glyphs tab showing every mapped character, and a License tab for metadata,
  license and embedding permissions.
- Editing of family and style names, metadata and license fields before saving.
- Debug page showing the evidence behind each font's name, where fonts can be
  regrouped into families and their styles renamed.
- Saving as Desktop (`.ttf`/`.otf`) or Web (WOFF2) files, with subsets merged
  and name records rewritten.
- Name deduction for fonts with missing or junk names, from their `@font-face`
  rule and URL.
- Optional `~/.config/noodle/config.toml` for the output folder and default
  format.

[Unreleased]: https://github.com/curtismoncoq/noodle/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/curtismoncoq/noodle/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/curtismoncoq/noodle/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/curtismoncoq/noodle/releases/tag/v0.1.0
