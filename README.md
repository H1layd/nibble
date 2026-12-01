# nibble

Package index and standard packages for the [bit](https://github.com/H1layd/Bit-lang) language.

```
bitc add strx        # in a project folder: writes bit.deps and bit.lock
```

```bit
use strx;
host { print(strx.shout("hi")); }
```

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
