# ui 0.5.0

An immediate-mode software UI written in bit. macOS 13+ and Windows 10+ use native `window`
primitives (AppKit/CoreText and GDI); drawing and widgets can also be tested
without a window on Linux. No external program, COM or graphics SDK is needed.
The default pixel font is built in; Native font selection uses installed families on each OS.
Requires Bit 0.1.9 or later for the typed-input stream and font measurement.

```bit
use ui;
host {
    ui.Draw d = ui.create("Bit UI", 640, 480);
    do(d >> font("sans", 18));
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
-32768..32768. Colors are `0xAARRGGBB`, BGRA bytes; color alpha is ignored; native glyph coverage blends RGB with the background.
Every frame should fill the whole buffer. `pixels`, `width`, `height` expose the
raw surface for custom drawing; leave resource/size fields under the package's
control. Surface dimensions are 0..32768; a real window needs positive dimensions.

The original bitmap font contains uppercase Latin and Russian, digits and basic
punctuation. Lowercase uses uppercase shapes. Unknown characters draw `?`;
newline advances nine pixels. Glyphs are 5x7, six-pixel horizontal advance, no
system font dependency. Text input is provided by WindowFrame; IME composition is not exposed.

With the default pixel font, widgets use a vertical layout: 12-pixel inset, 26-pixel controls, 32-pixel row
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

## Font family and size (0.2.0)

Requires Bit 0.1.3 or later. Coordinates in text(x,y,value,color) are positions.
Existing calls keep the original pixel font until changed.

```bit
do(d >> font("sans", 18));
do(d >> text(20, 20, "Hello, Windows!", 0xFFFFFFFF));
do(d >> font("Consolas", 24) >> label("Monospaced text"));
do(d >> font("pixel", 14)); # twice the original bitmap height
```

On Windows pass an installed family, e.g. Segoe UI, Arial, Consolas or Times New
Roman. Aliases sans, mono and serif select Segoe UI, Consolas and Times New Roman.
Sizes are 6..256 pixels. Windows renders real upper/lowercase and Cyrillic with
grayscale antialiasing into the BGRA buffer. Ampersands are literal; newlines and
tabs work. Text is clipped, not wrapped. Glyph coverage blends with the background;
alpha still has no window transparency meaning. Shaping follows Windows GDI.
Missing families fail through recover instead of silently substituting a font.

Selection persists across frames and is shared by Draw aliases. Failed selection
keeps the previous font. All widgets use the selected font; rows and hit areas grow
with its height. Changing it mid-frame affects subsequent widgets. Each drawing
call releases its font, DC and bitmap, including on failure. No shell, external
rasterizer or bundled font file is used.

Pixel mode works on all targets and uses nearest-neighbor scaling, retaining the
old uppercase/unknown-character limitations. Native font selection on Linux
currently raises a recoverable error; the default headless pixel renderer still
works. Synchronize concurrent mutations of Draw/its buffers yourself. Custom TTF
loading remains outside the package; text fields are described below.

Validation (2026-12-04): pixel scaling/layout tests pass on macOS and Linux. On a
live Windows desktop, installed fonts, Cyrillic, clipping, widgets and the font
demo pass. After 1,000 native text-rendering cycles GDI object counts stayed 1 -> 1.

## Design, layout and animation (0.3.0)

You can combine drawing primitives and independently positioned controls in any
order. The built-in row widgets remain available. Coordinates are integer client
pixels; drawing order determines which element appears on top. This is a CPU
software renderer, not a GPU scene graph. Large animated surfaces and many shadow
layers cost work proportional to the pixels drawn; measure your target machine.

### Appearance and free positioning

```bit
ui.Style colors = ui.light();
do(colors >> radius(12) >> padding(14) >> accent(0xFF247C67));
do(d >> style(colors));
if d >> button_at("save", "Save document", 24, 80, 220, 44) { print("saved"); }
bool enabled = d >> checkbox_at("enabled", "Enabled", true, 24, 140, 220, 32);
dec gain = d >> slider_at("gain", 0.5, 0.0, 1.0, 24, 190, 220, 12);
```

`dark()` and `light()` return editable `Style` records. Fields: `background`,
`hover`, `pressed`, `ink`, `accent`, `radius` and `padding`. `style` snapshots the
record, so editing the original afterwards does not silently change the drawing.
Radius is 0..16384, padding 0..256. The existing row button and labels also use
selected style colors; positioned widgets expose the full style consistently.
The original row checkbox/slider retain their legacy track decoration.

Positioned controls use explicit stable IDs, separate from captions; captions can
change or repeat. IDs share a per-frame namespace with row widget labels and must
be nonempty and unique. State persists in Draw; `reset` clears checkbox/slider
state. Buttons activate on release over the same rectangle where the press began;
sliders retain drag capture outside their rectangle. Hit tests respect the origin
and clip. Hit regions are rectangular even for rounded controls. `hovered(x,y,w,h)`
lets you implement custom feedback. Overlapping controls are not event-routed: do
not submit an obscured control, or gate it behind your own modal/interaction logic.
Keyboard focus, editable text and assistive-technology integration are not added
by this version.

### Painting primitives

| Method | Meaning |
| --- | --- |
| `rounded(x,y,w,h,r,color)` | Filled rounded rectangle; radius clamps to half the smaller dimension |
| `border(x,y,w,h,r,thickness,color)` | Hollow rounded outline; does not erase its interior |
| `gradient(x,y,w,h,first,last,vertical)` | Linear gradient, endpoints included; false means horizontal |
| `rounded_gradient(x,y,w,h,r,first,last,vertical)` | Gradient with the same rounded silhouette as rounded/border |
| `shadow(x,y,w,h,r,spread,color)` | Layered soft shadow, spread 0..32; draw it before its panel |
| `save` / `restore` | Push/pop origin, clip, opacity and font; at most 128 nested contexts |
| `translate(x,y)` | Add an offset to subsequent drawing and widget hit tests |
| `clip(x,y,w,h)` | Intersect with the current clip; cannot expand it |
| `opacity(alpha)` | Multiply current opacity by alpha/255 (0..255) |

New shape/layout dimensions are 0..32768, coordinates +/-1000000. Invalid values
fail through `recover`. Zero dimensions draw nothing. Shapes have pixel edges;
this release does not add vector path antialiasing. Shadow spread is a bounded
layer approximation of outer rings, not a Gaussian blur; the interior is left for
the panel to paint. Colors are `0xAARRGGBB`, stored as BGRA;
alpha in the color is stored literally as before. Use `opacity`, not the color's
alpha byte, to blend onto the existing opaque canvas. This does not make the OS
window transparent. `mix_color(a,b,t)` interpolates all four channels, t in 0..1.

```bit
do(d >> save >> translate(40, 100) >> clip(0, 0, 300, 180) >> opacity(220));
do(d >> shadow(8, 8, 260, 140, 16, 10, 0xFF000000));
do(d >> rounded(8, 8, 260, 140, 16, 0xFF20352C));
do(d >> border(8, 8, 260, 140, 16, 1, 0xFF57886D));
do(d >> text(28, 28, "Your panel", 0xFFFFFFFF) >> restore);
```

Clipping and opacity apply to shapes, pixel fonts and Windows fonts alike. Native
text uses a temporary coverage mask when clipping/blending is needed; restrict the
clip to the text's panel to bound its cost. `save` is not automatic cleanup: pair
it with `restore`, including your `recover` branch. Frame start (`begin` or
`frame_input`) resets origin, clip, opacity and the context stack. Selected font,
style, widget state and animations persist. `fill` also respects the current
context: clear the whole canvas before entering a translated/clipped context.
Draw fields are implementation state; use these methods rather than changing
origins, clip bounds or internal maps directly. Synchronize shared Draw access.

### Responsive rectangles

`box(x,y,w,h)` constructs a `Box` with `x`, `y`, `width`, `height` fields.
`area >> inset(padding)`, `area >> column(index,count,gap)` and
`area >> row(index,count,gap)` return new boxes without changing the original.
Splits distribute integer remainder pixels so the last edge exactly matches the
container; count is 1..1024. Padding and gaps must fit.

```bit
ui.Box body = ui.box(0, 0, d >> width, d >> height) >> inset(24);
ui.Box left = body >> column(0, 2, 20);
ui.Box right = body >> column(1, 2, 20);
do(d >> rounded(left >> x, left >> y, left >> width, left >> height, 12, 0xFF20352C));
```

Recompute rectangles after `begin` each frame so they follow a resized client area.
For very small windows, switch to a compact layout instead of requesting negative
sizes or gaps that do not fit. The package does not measure text or perform an
automatic CSS/flex layout.

### Interruptible animation

```bit
do(d >> motion("panel", 0.0)); # initializes once, not every frame
# begin samples os >> clock once; use frame_time(ms) for headless/manual frames.
dec progress = d >> animate("panel", 1.0, 400, "out");
num offset = ((1.0 - progress) * 40.0) >> fixed(0) >> num;
num alpha = (progress * 255.0) >> fixed(0) >> num;
do(d >> save >> translate(0, offset) >> opacity(alpha));
# ...panel drawing...
do(d >> restore);
```

`animate(id,target,duration_ms,curve)` returns a dec. Curves are `linear`, `in`
(cubic), `out` (cubic) and `smooth` (smoothstep). When the target changes, the new
transition starts from the value reached at this frame, including an interrupted
transition. No endpoint jump; velocity continuity is not promised. If the target
is unchanged, duration/curve do not restart the transition. A new ID starts at its
target unless seeded with `motion(id,initial)`. Duration 0 is immediate; range is
0..86400000 ms. Values must be finite and in +/-1e15.

`frame_time(ms)` requires nondecreasing nonnegative milliseconds. Manual/headless
frames must advance it explicitly; `frame_input` alone does not sample a clock.
Do not mix your artificial timeline with a live window's `begin` clock.
`reduced_motion(true)` makes subsequently sampled transitions immediate and keeps
them settled when motion is enabled again. Expose a setting in your app; OS motion
preferences are not detected automatically. `easing(t,curve)` is also available
separately. `forget_motion(id)` removes one transition; `clear_motion` removes all.
There is a limit of 4096 retained motion IDs: reuse stable IDs, and forget dynamic
ones when their content disappears. Animation IDs have their own namespace and
are not widget IDs.

### Runnable showcase

The installed package includes `examples/design.bit` and `examples/scene.bit`.
Build/run `examples/design.bit` from the package sources on Windows with Bit 0.1.3+.
The scene demonstrates responsive cards, installed fonts, shadows, gradients,
entrance animation, a retargeting meter, replay, an accent slider and a reduced
motion switch. No browser, external UI framework or external drawing program is
used. Rendering speed depends on canvas size, font masks and shadow layers.

## Visual fixes in 0.3.1

Use `rounded_gradient` to fill a rounded panel directly. An inset rectangular
gradient can leave a straight strip inside its rounded background; clipping a
rectangle is not a rounded mask. The showcase now uses the matching silhouette.

Positioned checkboxes have a square silhouette with a check mark; their corner
radius is capped at one quarter of their side so they cannot look like radio
buttons. Positioned sliders draw a thin track and a visible thumb within their
provided rectangle; use a height of at least 28 for a practical mouse target.
The showcase keeps its header font stable between frames and hides the lower
card subtitle when the client height is below 560, rather than drawing it
outside its card. Compact mode remains available below 720x540.


## Text field (0.4.0)

Requires Bit **0.1.9**. A field uses a stable, unique ID; its initial string is
read only on first appearance. The package keeps value, cursor, selection,
scroll position and keyboard repeat inside Draw. Returned strings are owned
snapshots and survive later edits. Use `examples/input.bit` for a complete app.

```bit
do(d >> font("sans", 18)); # real lowercase/Cyrillic, not pixel-font shapes
# Inside begin/finish:
string name = d >> text_field("name", "");
if d >> text_changed("name") { print(name); }
if d >> text_submitted("name") { print("Accepted: {name}"); }
```

| Method | Behavior |
|---|---|
| `text_field(id, initial)` | draw one line and return its current string |
| `text_changed(id)` | true after a user edit in this frame |
| `text_submitted(id)` | true after Enter in the focused field this frame |
| `set_text(id, value)` | replace/reset the field, put cursor at end |
| `focus_text(id)` | programmatically focus the given field |
| `text_overflow` | native input queue overflow or field capacity reached this frame |
| `measure(text)` | width in pixels with current font; multiline returns widest line |

Click to focus/place the cursor; drag or Shift+click selects. Left/Right,
Home/End, Shift navigation, Ctrl+A, Backspace and Delete work. Held editing keys
repeat after 400 ms, at most once per 40 ms frame interval. Ctrl+Alt does not
trigger Ctrl+A, allowing AltGr input. Enter submits, Escape and Tab remove focus;
clicking outside also removes focus. Tab does not yet cycle through fields.
The caret blinks; the horizontal viewport follows it, with text/selection clipped
to the field. No need to manage cursor or selection in application code.

The limit is **4096 Unicode code points**, not bytes. Extra user input is ignored
and sets `text_overflow`; replacing selected text still works at the limit.
Oversized initial/set_text strings fail through recover. These programmatic
strings strip CR/LF and replace tabs with spaces. Incoming Enter submits and Tab
removes focus instead of inserting a character. A window queues at most 256
scalars per poll; check overflow if losing text is unacceptable.

This is a **single-line** LTR field. Editing addresses Unicode code points;
combining sequences and emoji clusters may be split. No clipboard, undo, word
navigation, bidirectional caret layout, IME composition, multiline wrapping or
vertical scrolling yet. Native fonts work on macOS and Windows. The built-in pixel font
works headlessly on all systems but has the limited glyph shapes described above.
`reset` also clears fields and focus. To test without a window, call
`frame_input(...) >> text_input(typed) >> key_input(code, held, pressed)` before
rendering widgets; `frame_input` resets typed/key/overflow and change/submit flags.

Regression: `tests/ui_text_field.bit` covers Unicode, alias lifetime, selection,
focus, AltGr, repeat and limits. `tools/test_ui_package.py --compiler /path/bitc
--windows-host dtwin` installs the package offline and exercises the real field
with Windows messages, including a captured Cyrillic window.

## macOS and scrolling input (0.5.0)

Requires Bit **0.1.9**. The same create/begin/finish/close loop runs natively on
macOS arm64 and x86-64. All window operations must run on the **main thread**;
violations fail through recover. AppKit/CoreText are OS frameworks, with no
external utility, SDK, browser or separately installed rendering library at run time.
Mac coordinates are logical points; the software buffer is scaled on Retina,
not a separate native-resolution backing canvas. Command maps to Ctrl (17),
Option to Alt (18); ordinary layout-dependent key characters arrive as UTF-8.
IME/preedit, dead-key text composition and clipboard support remain absent.

Use `font("sans",18)`, `font("mono",20)` or `font("serif",20)` for portable choices.
They select Helvetica/Menlo/Times on macOS and Segoe UI/Consolas/Times New Roman
on Windows. Exact families, e.g. Helvetica Neue, must be installed locally.
Changing a font alias no longer replaces selected_font with a Windows-only name.

`d >> wheel` exposes this frame's vertical wheel delta: positive up, 120 units
per wheel notch; trackpads may give smaller deltas. It resets at begin/frame_input.
`d >> key_down(code)` and `d >> key_pressed(code)` expose the polled keyboard;
PgUp/PgDn are 33/34, Home/End 36/35. In headless tests supply
`wheel_input(delta)` and `key_input(code, held, pressed)` after frame_input.

There is still **no automatic scrolling container or multiline editor**.
The runnable `examples/scroll.bit` shows explicit wheel/PageUp/PageDown scrolling
with the existing clip/translate operations; `examples/input.bit` shows text entry.
A minimal state update in a custom viewport is:

```bit
do(offset >> ch(offset-(d >> wheel)/4));
if d >> key_pressed(33) { do(offset >> ch(offset-300)); }
if d >> key_pressed(34) { do(offset >> ch(offset+300)); }
# Clamp offset, then save/clip/translate/draw/restore.
```

Mac core regression: tools/test_window_macos.py in Bit-lang creates real Cocoa
windows/events and checks raster capture, Unicode conversion, key/mouse queues,
resize, close, main-thread guards and resource cycles on both architectures.
The package's offline tests cover wheel/key snapshot reset on all three systems.
