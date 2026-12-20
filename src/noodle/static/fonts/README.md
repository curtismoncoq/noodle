# Page fonts

Both fonts are modified and renamed copies of open-licensed Google fonts. "Noodle
LLC" is a joke, not a company.

| File | Source and changes | License |
| --- | --- | --- |
| `NoodleSansFlex-Regular.ttf` | [Google Sans Flex](https://github.com/google/fonts/tree/main/ofl/googlesansflex), subset to 227 Latin characters, axes limited to `opsz`, `wght` 400–520 and `ROND`, renamed | SIL OFL 1.1, `NoodleSansFlex-LICENSE.txt` |
| `NoodleSymbols-Regular.ttf` | [Material Symbols Outlined](https://github.com/google/material-design-icons/tree/10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7/variablefont), subset to the icons the page uses, `opsz` fixed at 24 and `wght` at 400, renamed | Apache 2.0, `NoodleSymbols-LICENSE.txt` |

`NoodleSymbols-Regular.ttf` holds only the icons the page uses today. An icon
name that isn't in it shows as plain text, so rebuild the subset when adding one.
