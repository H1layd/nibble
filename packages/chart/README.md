# chart 0.1.0

Line and bar charts as SVG, written in Bit. Depends on svg 0.1.0.

```bit
use chart;
host {
    mas values = (2, -1, 5);
    mas labels = ("Monday", "Tuesday", "Wednesday");
    all drawing = chart.line(values, labels, 640, 360);
    file output = "chart.svg";
    do(drawing >> save(output));
}
```

`line(values, labels, width, height)` and `bar(...)` return `svg.Canvas`. Use
`>> write` for SVG text or `>> save(file)` to write it. Values are a homogeneous
`mas(num)` or `mas(dec)`; labels are `mas(string)` with the same length.

There must be 1..10000 finite values. Width is 200..1000000 and height is
140..1000000. Invalid data fails through recover. Negative, zero, constant,
single-point, subnormal and very large finite values are supported; normalization
avoids overflowing when the data spans both ends of binary64. Integers are
converted to binary64 for plotting, so values above 2^53 may round.

The chart uses a fixed dark palette, an automatic vertical scale, and at most ten
regular labels plus the last label. Labels longer than 18 characters are shortened;
all text is XML-escaped by svg. Bars include a zero baseline and distinguish
positive/negative values. The reported extrema are data extrema. SVG output is
deterministic. Rendering the SVG does not execute JavaScript or fetch resources.
There is no raster export, pie chart, interactive plotting or automatic browser
launch. The returned canvas can be extended with svg drawing methods.
