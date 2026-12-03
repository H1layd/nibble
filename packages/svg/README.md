# svg 0.1.0

SVG documents built in bit. Rectangles, circles, lines, escaped text and alpha
colors. No package dependencies, helper programs or native window required.
Apache-2.0. Open the saved SVG in a browser or another SVG viewer.

```sh
bitc add svg
```

```bit
use svg;
host {
    svg.Canvas d = svg.create(320, 120);
    do(d >> rect(0, 0, 320, 120, 0xFF18202A));
    do(d >> circle(40, 60, 16, 0x80445566));
    do(d >> line(0, 0, 320, 120, 0xFF00FF00, 2));
    do(d >> text(16, 64, "Hello, bit", 0xFFFFFFFF, 24));
    file output = "hello.svg";
    do(d >> save(output));
}
```

## API

| Function/method | Behavior |
|---|---|
| `create(width, height)` | new `Canvas`; positive integer dimensions |
| `d >> rect(x, y, width, height, color)` | filled rectangle |
| `d >> circle(x, y, radius, color)` | filled circle with center x/y |
| `d >> line(x0, y0, x1, y1, color, width)` | line with the given stroke width |
| `d >> text(x, y, value, color, size)` | escaped text; x/y is the text baseline |
| `d >> clear` | remove all shapes, preserving canvas dimensions |
| `svg.write(d)` / `d >> svg.write` | complete SVG document as `string` |
| `d >> save(file)` | write the document using bit's file API |
| `svg.escape(value)` | escape text for XML; reject forbidden XML 1.0 characters |

Drawing, `clear` and `save` return the same canvas, allowing chains. `write` is
repeatable and does not consume shapes. `save` overwrites the destination; I/O
errors follow the regular file API. Serialization itself uses no filesystem.
Canvas assignment shares its record: drawing/clearing through an alias affects the
original. Ordinary record/array ownership releases its memory; no `free` is needed.
`width`, `height` and `parts` are implementation storage; use the public functions
instead of editing them or inserting raw markup.

## Coordinates, colors and text

Coordinates start at the upper-left; y increases downwards. Integers only. The
canvas dimensions and nonnegative extents are at most 1,000,000; coordinates are
in -1,000,000..1,000,000. Zero-size shapes are permitted; canvas dimensions and
font size must be positive. The root viewBox matches the canvas dimensions.
Shapes are emitted in order, so later elements paint over earlier ones.

Colors are **0xAARRGGBB**, including alpha: `0xFFFF0000` is opaque red, `0x80FF0000`
is about half opacity, `0x00FF0000` is transparent. Opacity is serialized to six
decimal places. A bare RGB number has zero alpha and is transparent.

Text preserves Unicode and escapes `& < > " '`. Forbidden XML control characters
raise a recoverable `svg:` error. No script, external resource or raw-markup API is
provided. The SVG viewer renders the `sans-serif` font; glyph availability depends
on the viewer, and this package does not embed a font. Paths, gradients, images,
PNG export, animation and interactive widgets are outside this first version.

Invalid arguments fail through `recover` before adding the requested element.
Clearing does not resize the canvas. For another size, create a new canvas.

## Checks

`python3 tools/test_encoding_svg.py --compiler /path/to/bitc` installs svg and test
through an offline index, runs the test suites, then parses a saved SVG with an
independent XML parser. It checks geometry, opacity, UTF-8/escaping, invalid input,
aliases, clear and lock stability. Python is not a package dependency.
