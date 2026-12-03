# cli

[Русский](README.ru.md)

Command-line argument parsing for bit.

```sh
bitc add cli
```

```bit
use cli;

host {
    cli.Args a = cli.parse_with(term >> args, ("verbose",));
    print("verbose: {a >> cli.flag("verbose")}");
    print("name: {a >> cli.opt("name", "world")}");
    print("files: {a >> cli.positional >> join(", ")}");
}
```

`bitc run main.bit -- --verbose --name Bit a.txt b.txt` prints
`verbose: true`, `name: Bit`, `files: a.txt, b.txt`.

| Input | Result |
|---|---|
| `--name=value` | option `name` = `value` |
| `--name value` | option `name` = `value` |
| `--flag` | flag, when no value follows or the next token starts with `--` |
| `--` | every later token is positional |
| anything else | positional |

| Call | Meaning |
|---|---|
| `cli.parse(argv)` | parse a `mas` of strings |
| `cli.parse_with(argv, names)` | the same; `names` are always flags and never take the next token |
| `a >> cli.flag(name)` | `true` if the flag was given |
| `a >> cli.opt(name, fallback)` | option value or `fallback` |
| `a >> cli.has(name)` | given as a flag or an option |
| `a >> cli.positional` | positional arguments, in order |

Without `parse_with`, `--debug file.txt` reads `file.txt` as the value of `debug`:
the parser cannot know which names are boolean. List such names in `parse_with`.
Short options (`-v`) are not parsed; they stay positional.
