# image 0.1.0

Raster graphics in bit: pixels, rectangles, lines, circles, a 5×7 bitmap font,
BMP and PPM export. No windows, external tools or package dependencies. Apache-2.0.
Drawing and the original bitmap glyphs are adapted from this repository's ui package.

```sh
bitc add image
```

```bit
use image;
host {
    image.Image d = image.create(160, 80);
    recover {
        do(d >> fill(0xFF18202A) >> rect(8, 8, 60, 20, 0xFF40536A));
        do(d >> circle(110, 30, 16, 0xFF00AA88));
        do(d >> text(12, 14, "Hello, bit", 0xFFFFFFFF));
        file output = "drawing.bmp";
        do(d >> save_bmp(output));
    } else { do(image.release(d)); do(term >> fail("drawing failed")); }
    do(image.release(d));
}
```

## API and ownership

`create(width,height)` → Image, initially transparent black. Dimensions 1..8192,
at most 16,777,216 pixels. Coordinates are zero-based, upper-left, y downwards.

| Method/function | Behavior |
|---|---|
| `d >> pixel(x,y,color)` | set one pixel; clips outside canvas |
| `get_pixel(d,x,y)` | read a color; fails outside canvas |
| `d >> fill(color)` | overwrite the whole canvas |
| `d >> rect(x,y,width,height,color)` | filled/clipped rectangle; nonpositive size is a no-op |
| `d >> line(x0,y0,x1,y1,color)` | Bresenham line, endpoints included |
| `d >> circle(x,y,radius,color)` | filled/clipped circle |
| `d >> text(x,y,value,color)` | 5×7 bitmap text, six-pixel advance, nine-pixel newline |
| `to_bmp(d)` / `to_ppm(d)` | new raw bytes containing the encoded image |
| `d >> save_bmp(file)` / `save_ppm(file)` | overwrite a file and release temporary encoding bytes |
| `release(d)` / `d >> release` | free pixels once; repeated calls are harmless |

Drawing and saving return the same Image for chains. Assignment shares its record;
release through any alias marks all aliases closed. Access/drawing/encoding after
release raises a recoverable image error. **Always release the image, including on
recover paths.** Record cleanup alone does not free its raw pixel buffer. Do not
free/edit the internal pixels descriptor directly. `to_bmp`/`to_ppm` return independent
raw bytes that the caller must free; they remain valid after image release.
`save_bmp`/`save_ppm` free their temporary buffer even when writing fails.

Colors are 0xAARRGGBB; memory is BGRA, four bytes per pixel. Drawing overwrites pixels;
there is no alpha blending. Alpha is stored/read in memory, but both exports are
24-bit RGB and **discard alpha** without compositing. Line coordinates are limited
to -32768..32768. Circle centers use the same range; radius 0..32768. Text is
clipped; unsupported glyphs use `?`. The font contains Latin/digits/punctuation and
Cyrillic glyphs, not arbitrary Unicode or variable font sizes. Many lowercase
characters share uppercase glyphs. Its lazy initialization
is locked, so independent images can draw text from separate threads. Concurrent
access/release of the same image still requires synchronization.

BMP: 54-byte header, BI_RGB, 24-bit BGR, negative height (top-down), zero-padded rows
to a four-byte boundary. PPM: binary P6 with max value 255, RGB top-down, no row
padding. No image loading, PNG/JPEG export, transformations, scaling or GPU rendering
yet. Serialization allocates another full image buffer; keep peak memory in mind.
Errors use the image prefix and can be caught by recover. File writing follows
bit's binary file API; the package does not promise atomic replacement.

## Checks

`python3 tools/test_more_packages.py --compiler /path/to/bitc --stage image`
installs offline, checks raster/font/alias/error cases and concurrent font init,
then independently parses BMP/PPM bytes for several widths, including every row
padding case, orientation, channel order and file paths containing spaces.
