# nibble

Package index and standard packages for the [bit](https://github.com/H1layd/Bit-lang) language.

```
bitc add strx        # in a project folder: writes bit.deps and bit.lock
```

```bit
use strx;
host { print(strx.shout("hi")); }
```

## Packages

| Package | Purpose |
|---|---|
| `term-ui` | Terminal frames, menus, tables, progress and input sequence decoding |
| `hash` | SHA-256, HMAC-SHA-256 and CRC32 |
| `webui` | Local browser buttons, fields and native event callbacks |
| `image` | Raster drawing, bitmap text and BMP/PPM export |
| `encoding` | Strict Base64 and hexadecimal on managed byte arrays |
| `datetime` | Gregorian dates, Unix seconds and RFC3339 with UTC or fixed offsets |
| `zip` | ZIP32 Store/Deflate reading and deterministic Store archives, with size and CRC checks |
| `chart` | Line and bar charts as SVG, including negative values and automatic scaling |
| `svg` | Vector documents: rectangles, circles, lines, escaped text and alpha |
| `test` | Test registration, assertions and recover checks |
| `strx` | Small string helpers |
| `web` | HTTP server helpers |
| `proxy` | Proxy helpers |
| `ui` | Immediate-mode raster interface, native window on Windows |
| `sysops` | Host inventory, service entries, remote console, update sync and upload helpers |

Package API guides live in `packages/<name>/README.md` and `README.ru.md` where available.
New package versions become installable from the public index only after their source
commit and then the index commit have been pushed.

## Layout

- `index/names` — every package name, one per line (used by `bitc search`).
- `index/<name>` — one line per version: `version source full-commit-sha path`.
  `source` is `https://github.com/<owner>/<repo>`; `path` is the package folder in that repo.
- `packages/<name>/bit.pkg` — `name`, `version`, `entry` (default `lib.bit`),
  `files` (everything to download), `dep <name> <version>` lines, `license` (SPDX id).

Names: 1–64 chars from `a-z`, `0-9`, `-`, starting with a letter. HTTPS sources only, no install
scripts. Files are fetched from `raw.githubusercontent.com` at the full commit SHA.

## Publishing

Commit the package, then open a pull request adding its name to `index/names` and a line to
`index/<name>` with the full SHA of that commit.

## License

The index and the packages in this repository are licensed under the Apache License 2.0
([LICENSE](LICENSE)). Each package states its license in `bit.pkg`.
