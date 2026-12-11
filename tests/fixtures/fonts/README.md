# Fixture fonts

| File | Source | License |
| --- | --- | --- |
| `Inter-Regular.woff2` | Inter 4.1 `web/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/releases/tag/v4.1)), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Regular.woff` | `Inter-Regular.woff2` above, re-wrapped as WOFF with fontTools (same face, other format) | SIL OFL 1.1, `Inter-LICENSE.txt` |
| `MaterialIcons-Subset.woff2` | Material Icons `iconfont/material-icons.woff2` ([material-icons@1.13.12](https://www.npmjs.com/package/material-icons/v/1.13.12), from [google/material-design-icons](https://github.com/google/material-design-icons)), subset to U+0061–0063, U+E000–E004, U+E00A–E00C with `pyftsubset --layout-features= --flavor=woff2` (8 of 11 code points in the PUA) | Apache 2.0, `MaterialIcons-LICENSE.txt` |
