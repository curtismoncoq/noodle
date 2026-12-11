# Fixture fonts

| File | Source | License |
| --- | --- | --- |
| `Inter-Regular.woff2` | Inter 4.1 `web/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/releases/tag/v4.1)), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Injected.woff2`, `Inter-Lazy.woff2`, and the `data:` URI in `site/discovery.css` | `Inter-Regular.woff2` above, subset with `pyftsubset --unicodes=… --layout-features='*' --flavor=woff2` to U+0030–0039, U+0041–005A and U+0061–007A respectively | SIL OFL 1.1, `Inter-LICENSE.txt` |
