# ui 0.1.1

An immediate-mode software UI written in bit. Windows 10+ uses native `window`
primitives and GDI; drawing and widget logic can also be tested without a window
on macOS/Linux. No external program, system font, COM or graphics SDK is used.
Requires a bit compiler with `window` support.

```bit
use ui;
host {
    ui.Draw d = ui.create("Bit UI", 640, 480);
    while d >> alive {
        do(d >> begin >> fill(0xFF18202A));
        if d >> close_requested { do(d >> close); break; }
        do(d >> label("Hello, bit"));
        if d >> button("Save") { print("saved"); }
        bool enabled = d >> checkbox("Enabled", true);
        dec amount = d >> slider("Amount", 0.5, 0.0, 1.0);
        do(d >> finish);
        do(term >> wait(10));
    }
}
```

Call `begin` once, describe every visible widget, then `finish`, each frame.
`alive` stays true after X until explicit `close`. Close from the creating thread,
including after recoverable failures. `close` is repeatable and frees the pixel
buffer and window; all aliases share its closed flag. For a headless drawing
surface use `surface(width,height)` and explicitly `release` it. Never call
`release` on a live window: use `close`, which releases both resources.

Drawing chains return the same `Draw`: `fill(color)`, `rect(x,y,w,h,color)`,
`line(x0,y0,x1,y1,color)`, `text(x,y,value,color)`. Coordinates are client pixels,
origin top left. Rectangles/text are clipped; line endpoints must lie in
-32768..32768. Colors are `0xAARRGGBB`, BGRA bytes; alpha is ignored, no blending.
Every frame should fill the whole buffer. `pixels`, `width`, `height` expose the
raw surface for custom drawing; leave resource/size fields under the package's
control. Surface dimensions are 0..32768; a real window needs positive dimensions.

The original bitmap font contains uppercase Latin and Russian, digits and basic
punctuation. Lowercase uses uppercase shapes. Unknown characters draw `?`;
newline advances nine pixels. Glyphs are 5x7, six-pixel horizontal advance, no
system font dependency or text input/IME support.

Widgets use a vertical layout: 12-pixel inset, 26-pixel controls, 32-pixel row
advance (`label` advances 24). `label(text)` returns the drawing object;
`button(label)` returns true on release inside a button pressed there.
Dragging outside cancels the click. `checkbox(label, initial)` returns a bool;
`slider(label, initial, min, max)` returns a dec and updates while dragging.
The initial value is used only the first time a label appears; state then stays
inside `Draw`. Slider limits must be ordered finite values; initial values should
be finite. Values are clamped to the current range.

Labels identify state and must be unique within a frame, across all widget kinds.
Repeated labels fail through `recover`. Keep labels stable across frames; dynamic
labels retain entries until `reset` or the drawing object is released by its last
owner. `reset` clears checkbox/slider state and active capture. Application code
may keep returned values for its own work, but need not store widget state.

`begin` polls input and reallocates the pixel buffer if the client size changes.
`finish` returns false if another resize races the presentation: start the next
frame and redraw. Other errors propagate through `recover`. A minimized window
has a 0x0 frame and is safe to draw. No buffer is stretched.

For deterministic tests, `frame_input(x,y,held,pressed,released)` starts a
headless frame and supplies a mouse snapshot; widgets use exactly this same
logic in the live window. The mouse fronts must describe one consistent frame.
Window frames/keyboard can be read with `(d >> handle >> get) >> key(code)` etc.;
`begin` already performs the required window poll.

Tests: `tests/ui_surface.bit` uses the `test` package. The offline installer test
is `python3 tools/test_ui_package.py --compiler /path/to/bitc`.
