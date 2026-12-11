# Fixture fonts

| File | Source | License |
| --- | --- | --- |
| `Inter-Regular.woff2` | Inter 4.1 `web/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/releases/tag/v4.1)), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Bold-CFF.woff2` | Inter 4.1 `extras/otf/Inter-Bold.otf` (CFF outlines, same release), subset to U+0020–007E with `pyftsubset --layout-features='*' --flavor=woff2` | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `Inter-Latin1.woff2` | Inter 4.1 `docs/font-files/Inter-Regular.woff2` ([rsms/inter](https://github.com/rsms/inter/tree/v4.1)), subset to U+0020–007E, U+00A0–00FF with `pyftsubset --layout-features='*' --flavor=woff2` (Inter has no U+00AD; unmapped alternates kept) | SIL OFL 1.1, `Inter-LICENSE.txt` (no Reserved Font Name) |
| `InterVariable.woff2` | Inter variable `ofl/inter/Inter[opsz,wght].ttf` ([google/fonts](https://github.com/google/fonts/tree/main/ofl/inter)), subset to U+0020–007E with `pyftsubset --layout-features='kern' --flavor=woff2`; axes `opsz` 14–32, `wght` 100–900 | SIL OFL 1.1, `InterVariable-LICENSE.txt` (no Reserved Font Name) |
