# term-ui 0.1.0

Terminal drawing in bit, without curses or helper programs. Apache-2.0.

```sh
bitc add term-ui
```

A hyphenated package needs an explicit module alias:

```bit
use term-ui as tui;
host {
    tui.Screen s = tui.create(40, 8);
    do(s >> box(0, 0, 40, 8) >> label(2, 1, "Bit"));
    do(s >> progress(2, 3, 32, 60, 100));
    print(tui.render(s));
}
```

## Drawing

`create(width,height)` returns a shared Screen, initially spaces; width 1..500,
height 1..200. Coordinates are zero-based, upper-left. `label(x,y,text)` clips at
screen edges. `box(x,y,width,height)` draws an ASCII border (minimum 2×2).
`progress(x,y,width,value,total)` draws a bracketed bar; 0 ≤ value ≤ total and
positive total. `menu(x,y,entries,selected,width)` marks a zero-based selection
with `>`, or accepts -1 for no selection. `table(x,y,headers,rows,width)` uses
uniform column widths; each row is a tab-separated string with the same number
of fields as headers. Menus/tables truncate long cells and pad short ones.
`clear` fills spaces. All drawing methods return the same screen for chaining.
Aliases share changes; do not edit the implementation fields directly.

`render(screen)` returns plain text with LF row separators and no final newline
or terminal control codes; use it for logs and tests. Label C0/C1 controls are
rejected, so ESC cannot be injected into rendered labels. Unicode is retained;
layout counts code points, not terminal display columns. Combining marks, emoji
and wide CJK characters can misalign; use single-column characters for exact grids.

## Terminal session and input

`begin(mouse)` enables raw input, switches to the ANSI alternate screen and hides
the cursor; true also requests SGR mouse reporting. `screen >> show` writes cursor
home plus the full frame. `finish()` disables mouse reporting, restores the cursor
and primary screen, then disables raw input. Always call finish on normal exit and
in your recover branch. Sessions are explicit, not nestable; call them on the main
thread. ANSI/VT support is required (Windows Terminal or a VT-enabled console on
Windows). The package does not launch a shell or change console modes via utilities.
No automatic terminal-size discovery, resize handling or per-cell colors yet.

`decode(sequence)` parses one **complete** key/SGR mouse sequence into Event:
`kind` is key/mouse/unknown; `value` is a character or up/down/left/right, enter,
escape, backspace. Mouse x/y are zero-based, `button` is the original SGR bitfield
(including modifiers/wheel bits), `pressed` distinguishes M from m. Invalid input
returns unknown. `key()` reads one runtime `term >> key` character then decodes it;
it blocks and does not assemble multi-character arrow/mouse sequences. For such
input, collect a complete sequence in the application and pass it to decode.
A standalone Esc returns immediately; there is no hidden extra read or timeout.
For a simple interactive loop, j/k and q avoid escape-sequence assembly.

Errors have a term-ui prefix and are recoverable. A failed drawing call may have
already drawn earlier valid cells (for example a later malformed table row).
Memory is managed automatically; there is no raw pixel buffer or free operation.

## Checks

`python3 tools/test_more_packages.py --compiler /path/to/bitc --stage term-hash`
installs packages through an isolated offline index and runs raster-layout,
clipping, aliases, widgets, invalid-input and key/SGR mouse decoding checks.
