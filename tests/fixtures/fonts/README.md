# Fixture fonts

| File | Source | License |
| --- | --- | --- |
| `Inter-Regular.woff2` | Inter 4.1 `web/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/releases/tag/v4.1)), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Regular-subset-{A,B,C}.woff2` | `Inter-Regular.woff2` above, split with `pyftsubset --layout-features='*' --flavor=woff2` into U+0020–003F, U+0040–005F and U+0060–007E (B and C also keep U+0020, as Google Fonts subsets do); used by `site/subsets.html` | SIL OFL 1.1, `Inter-LICENSE.txt` |
