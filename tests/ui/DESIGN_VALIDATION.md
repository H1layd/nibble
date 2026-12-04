# UI 0.3.0 validation — 2026-12-04

Package source: cf90aff674b0f257929312dcc7e7e27566fbeaff.
No language compiler, runtime or seed files changed in this update.

## Installed-package checks

`tools/test_ui_package.py --compiler PATH --revision FULL_SHA` installs ui/test
through a temporary offline index and compiles using `use ui;` / `use test;`.
The exact source commit passed:

- macOS ARM64 and x86-64: four existing surface/state/error cases, one font-scale
  case, five new context/shape/widget/animation/layout cases on each architecture.
- Arch x86-64: the same ten cases through the native compiler and offline installer.
- Windows x86-64: five new portable cases, one native clipped/translucent-text case,
  two existing native-font cases; live button/checkbox/slider input and close.
- GDI resources remained 1 -> 1 after the existing 1,000-cycle native text fixture.
- Installed example files compiled as a Windows application. The new scene opened
  on the real desktop; four different presented-frame hashes confirmed animation.
  The controller sent replay input, captured the final scene and closed it with
  exit code zero. Replay widget semantics are covered by the positioned-button
  unit test; the desktop driver does not separately assert the replay transition.

Artifacts outside Git: check-results/ui-design-release/ in the parent workspace.
Log: /tmp/bit-ui-design-release.log. Arch uses --surface-only (no window backend).

## Rendering cost

The initial scene rendered 23 frames in 6,890 ms (about 3.3 fps). Its shadow filled
an entire rounded panel for every layer, and rectangles called the checked pixel
function per pixel. The final implementation draws nonoverlapping outer shadow
rings and writes opaque spans directly after clipping them once.

On the same Windows machine, the final exact source rendered 179 frames in
6,406 ms (about 28 fps), including entrance, screenshots, native text and the
explicit 16 ms frame sleep. These are descriptive end-to-end demo measurements,
not a stable microbenchmark or a promised frame rate. A separate Mac probe drew
30 940x640 raster frames (fill/shadow/rounded/gradient) in 113 ms.

## Limits

CPU software rendering, pixel-edged shapes and layered ring shadows. Windows-only
native windows/fonts; portable headless pixel drawing on Mac/Linux. No automatic
OS reduced-motion query, GPU backend, editable text, keyboard focus navigation,
screen-reader integration, Gaussian blur or CSS/flex text layout. Hit rectangles
are not occlusion-routed. Keep explicit save/restore balanced across recover.

The immutable index entry is added only after the committed snapshot checks.
Publishing remains the owner's action; publish Bit 0.1.3+ before ui 0.3.0.

## Visual corrections in 0.3.1

Source 1e746bc6958714947909320cb8cd68da4ccebe3f adds a rounded gradient with the
same silhouette as rounded/border. The showcase's straight inset gradient strip
is gone. Positioned checkboxes are square with a check mark; sliders have a
visible thumb and centered thin track. The example uses a 28-pixel slider target,
a stable header font and a height-dependent lower-card subtitle.

Exact-SHA offline package tests passed on Mac ARM64/x86-64, Arch x86-64 and live
Windows. Pixel regressions cover gradient endpoints/corners, checkbox silhouette
and slider thumb placement. A Windows scene test verifies that the entire region
below the lower card stays background-colored at 720x540 and that compact mode
works at 640x480. Previous window interactions, animation, font rendering and
1,000-cycle GDI resource checks also pass. The actual desktop screenshot was
visually inspected after these corrections.

Artifacts: parent workspace check-results/ui-visual-fixes-release/.
Log: /tmp/bit-ui-visual-fixes-release.log. Index versions remain immutable.
