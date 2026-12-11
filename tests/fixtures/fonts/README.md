# Fixture fonts

| File | Source | License |
| --- | --- | --- |
| `Inter-Regular.woff2` | Inter 4.1 `web/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/releases/tag/v4.1)), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Bold-CFF.woff2` | Inter 4.1 `extras/otf/Inter-Bold.otf` (CFF outlines, same release), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Latin1.woff2` | Inter 4.1 `docs/font-files/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/tree/v4.1)), subset to U+0020–007E, U+00A0–00FF with `pyftsubset --layout-features='*' --flavor=woff2` (Inter has no U+00AD; unmapped alternates kept) | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `InterVariable.woff2` | Inter variable `ofl/inter/Inter[opsz,wght].ttf` ([google/fonts](https://github.com/google/fonts/tree/main/ofl/inter)), subset to U+0020–007E with `pyftsubset --layout-features='kern' --flavor=woff2`; axes `opsz` 14–32, `wght` 100–900 | SIL OFL 1.1, `InterVariable-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Regular.woff` | `Inter-Regular.woff2` above, re-wrapped as WOFF with fontTools (same face, other format) | SIL OFL 1.1, `Inter-LICENSE.txt` |
| `MaterialIcons-Subset.woff2` | Material Icons `iconfont/material-icons.woff2` ([material-icons@1.13.12](https://www.npmjs.com/package/material-icons/v/1.13.12), from [google/material-design-icons](https://github.com/google/material-design-icons)), subset to U+0061–0063, U+E000–E004, U+E00A–E00C with `pyftsubset --layout-features= --flavor=woff2` (8 of 11 code points in the PUA) | Apache 2.0, `MaterialIcons-LICENSE.txt` |
| `Inter-Regular-subset-{A,B,C}.woff2` | `Inter-Regular.woff2` above, split with `pyftsubset --layout-features='*' --flavor=woff2` into U+0020–003F, U+0040–005F and U+0060–007E (B and C also keep U+0020, as Google Fonts subsets do); used by `site/subsets.html` | SIL OFL 1.1, `Inter-LICENSE.txt` |
| `Corrupt.woff2` | Hand-made: a `wOF2` signature followed by text, so it can't be parsed (unparseable-capture fixture) | No font content |
| `Inter-Injected.woff2`, `Inter-Lazy.woff2`, and the `data:` URI in `site/discovery.css` | `Inter-Regular.woff2` above, subset with `pyftsubset --unicodes=… --layout-features='*' --flavor=woff2` to U+0030–0039, U+0041–005A and U+0061–007A respectively | SIL OFL 1.1, `Inter-LICENSE.txt` |
| `Inter-Regular-fsType.woff2` | `Inter-Regular.woff2` above, with OS/2 `fsType` set to `0x0104` (Preview & Print, no subsetting) by fontTools; used by `site/license.html` | SIL OFL 1.1, `Inter-LICENSE.txt` |
