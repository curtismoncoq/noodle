# How it works

noodle turns a URL into font files in four steps: **capture**, **catalog**,
**preview** and **save**.

## 1. Capture (`capture.py`)

Playwright launches the first Chromium browser that starts: Google Chrome, then
Edge, then Brave, Chromium, Vivaldi, Ardia or Dia from where they usually install, then
Playwright's own Chromium. Firefox and Safari can't be used, because capture
relies on Chrome's DevTools protocol. If none start, the CLI offers to download
Playwright's Chromium. Then it loads the page. noodle waits for the network to go idle, scrolls
to the bottom to trigger lazy loading, then waits again. With `--headed` the
window is visible and noodle waits for Enter, so you can accept cookies or log
in first. On macOS a visible run tries the default browser first, if it's one of
these. Dia is only used hidden, because its intro covers the page.

Every font response is kept, including `data:` URIs, which Playwright hides but
Chrome's DevTools protocol reports. noodle also reads the page's `@font-face`
rules, so each file is linked to the family, weight, style and
`unicode-range` the site declared for it.

## 2. Catalog (`catalog.py`)

Each captured file becomes an `Entry`, parsed with fontTools for its names,
axes, glyph coverage, metadata and embedding permissions. Then:

- **Duplicates** (the same face fetched twice) are dropped.
- **Subsets**: files the site split by `unicode-range` are grouped back into one
  face, and partial copies (small cuts made only for sample text) are folded
  into the full face.
- **Names**: when a font's own family or style name is missing or junk (hashes,
  `font1`, `featured`), noodle deduces it from the `@font-face` family and the
  URL. It drops version numbers, hashes and noise words, takes the trailing run
  of style words (`semi-bold`, `italic`) as the style, and lets the fonts of a
  site vote so one odd alias doesn't split a family. Variable fonts get their
  style from the OS/2 table.

`scan()` returns the finished `Catalog`.

## 3. Preview (`server.py`, `static/index.html`)

A small local HTTP server serves the page, the catalog as JSON
(`/api/fonts`) and each font's bytes (`/fonts/<id>`). The page is plain HTML
and JavaScript with no build step. Everything you change there (family and
style names, metadata, license fields, embedding, regrouping on the Debug page)
is kept as *edits* and only applied when you save.

## 4. Save (`save.py`, `edits.py`)

**Download all** posts the selection, edits and format to `/api/save`. For
each selected face, `save()`:

1. merges subset groups into one font (falling back to one file per subset if
   merging fails, with a warning);
2. applies the edits, rewriting name IDs 1, 2, 4, 6, 16 and 17 from the final
   family and style so the files install as one family;
3. writes **Desktop** files in their native flavour (`.ttf` for TrueType
   outlines, `.otf` for CFF) or **Web** files as WOFF2;
4. names each file `Family-Style.ext` and puts it in a subfolder named after
   its family, inside a folder named after the site.

Fonts noodle can't parse are written as their original bytes.
