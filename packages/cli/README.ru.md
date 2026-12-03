# cli

[English](README.md)

Разбор аргументов командной строки для bit.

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

`bitc run main.bit -- --verbose --name Bit a.txt b.txt` выводит
`verbose: true`, `name: Bit`, `files: a.txt, b.txt`.

| Ввод | Результат |
|---|---|
| `--name=value` | опция `name` = `value` |
| `--name value` | опция `name` = `value` |
| `--flag` | флаг, если значения нет или следующий токен начинается с `--` |
| `--` | все следующие токены — позиционные |
| остальное | позиционный аргумент |

| Вызов | Значение |
|---|---|
| `cli.parse(argv)` | разобрать `mas` строк |
| `cli.parse_with(argv, names)` | то же; имена из `names` всегда флаги и не забирают следующий токен |
| `a >> cli.flag(name)` | `true`, если флаг передан |
| `a >> cli.opt(name, fallback)` | значение опции или `fallback` |
| `a >> cli.has(name)` | передано как флаг или опция |
| `a >> cli.positional` | позиционные аргументы по порядку |

Без `parse_with` запись `--debug file.txt` читается как опция `debug` со значением
`file.txt`: парсер не знает, какие имена булевы. Перечисли такие имена в `parse_with`.
Короткие опции (`-v`) не разбираются и остаются позиционными.
