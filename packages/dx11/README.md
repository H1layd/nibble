# dx11 0.2.0

Direct3D 11 shapes inside a host application's `IDXGISwapChain::Present`.
This package is independent of `ui`. Build it into a Windows x64 DLL with Bit
0.1.7 or newer. The host loads the DLL and supplies its own swap chain and the
address of the DLL's exported frame callback. There is no remote loader.

```sh
bitc add dx11
bitc build overlay.bit --dll --export attach --export frame --export detach \
  --export status --export count --export outside -o overlay.dll
```

Start from [examples/overlay.bit](examples/overlay.bit), replacing its relative
import with `use dx11;`. The example exports `outside` only for a negative test;
real applications do not need that export. `frame` is called with four signed
64-bit numbers: client width, height, frame index (starting at 1), milliseconds
since installation. Exported callbacks use Microsoft's x64 ABI automatically.
The host obtains `frame` with `GetProcAddress` and passes its address to `attach`.

## API

| Function | Meaning |
| --- | --- |
| `install(swap_chain, callback)` | Attach to this swap-chain instance; positive token on success. |
| `uninstall(token)` | Restore its original vtable and release overlay resources. |
| `status(token)` | First overlay error in the most recent rendered frame; zero on success. |
| `rect(x,y,width,height,color)` | Fill a rectangle. |
| `rounded(x,y,width,height,radius,color)` | Fill an antialiased rounded rectangle. |
| `circle(center_x,center_y,radius,color)` | Fill an antialiased circle. |
| `clip(x,y,width,height)` | Replace the current clip rectangle; reset with the full frame. |

Drawing returns zero on success, a negative, sign-extended HRESULT on failure.
Coordinates are client pixels, with origin at the upper left. Color is
`0xAARRGGBB`, straight alpha; normal alpha blending combines it with the host's
frame. Radius is clamped to half the smaller rectangle dimension. Empty shapes
are successful no-ops. Sizes must be 0–32768, radii 0–16384, coordinates within
±10,000,000 and colors within 0–0xFFFFFFFF. Up to 4096 shapes per frame.
`clip` intersects the client area; each frame starts with the full area.

## Lifetime and threading

Install on the render thread, before that instance can enter `Present` on any
other thread. Only one attachment is supported per loaded DLL. Call drawing
functions only inside the frame callback. Install, status and uninstall belong
to the installing thread; wrong-thread status/uninstall and out-of-frame drawing
return `RPC_E_WRONG_THREAD`. A duplicate install returns an already-exists error.
Stale tokens return `E_HANDLE`. Test-only presents (`DXGI_PRESENT_TEST`) do not
invoke the callback. A present on another thread forwards to the host without
rendering the overlay.

Before detaching, the host must stop and join **all** concurrent callers of DLL exports and Present.
Call detach on the installing thread, outside the callback, then unload the DLL.
Keep the swap chain and callback alive until detachment. Do not unload an attached
DLL or call Present, detach, or throw a Bit runtime failure from the callback.
The package cannot make arbitrary host pointers or concurrent DLL unload safe.

The bridge clones only the instance vtable, preserves known SwapChain1–4 slots,
and atomically swaps the instance's vtable pointer. It does not modify shared
vtable memory or executable code. Every successful overlay frame saves/restores
the D3D11 pipeline using D3D11.1 context states. Back-buffer references are released
before forwarding Present, allowing the host to resize without an overlay resize
hook. The host still must release its own back-buffer references for ResizeBuffers.

## Requirements and limits

Windows with D3D11.1 device/context-state support; SDR BGRA8/RGBA8 UNORM,
single-sample swap chains. Uses system D3D/DXGI objects passed by the host and
embedded DXBC shaders. No shader compiler, assembler or linker runs during Bit
builds or in the application. Shader regeneration and the independent C test host
are developer maintenance tools only.

This first release hooks `Present`, not `Present1`. It has no general image textures,
batching, HDR, multisampling, remote injection, discovery of other processes,
or automatic unload. Active host GPU queries spanning the callback are not
isolated by context-state restoration. Each shape currently issues one Draw.

## Validation

`tools/test_dx11.py` in Bit-lang installs this package through an offline index,
builds deterministically with an empty helper PATH, then runs a cooperative Win32
host. Checks cover GPU pixel values, alpha, rounded corners, clipping, restoration
of non-default host pipeline state, resize, wrong-thread calls, invalid pointers,
repeated attach/detach and 100 DLL load/unload cycles with stable resource counts.
Desktop screenshots use actual screen capture, not a CPU rendering fallback.

## Changes in 0.1.1

Invalid circles now latch errors in `status`, including the first error of a frame.
Valid circles whose bounding box lies below the coordinate minimum are empty
successful draws; color and callback/thread checks still apply. The 0.1.0 index
entry remains unchanged. Bit 0.1.6 also validates the canonical IDXGISwapChain
interface before calling its methods: another COM interface returns E_NOINTERFACE.
Pass the actual base swap-chain pointer; QueryInterface for that IID must return
the same address. This does not make arbitrary non-COM pointers safe.

The shipped `tests/edge_cases.bit` fixture exercises 14 boundary scenarios and
repeated attachments. Use Bit-lang's `tools/test_dx11.py --stress` with `--host`
(and optionally `--hardware`, `--rgba`, `--flip`). Flip-discard tests use desktop
pixels because discarded buffers cannot provide valid post-Present GPU readback.

## Text and fonts (0.2.0)

Create installed Windows fonts after `install`, once, on the owning render thread:

```bit
num font = dx11.font("Segoe UI", 20);
# Inside frame:
do(dx11.text(20, 190, "Привет, мир!", 0xFFEAF2FF, font));
do(dx11.number(20, 230, index, 0xFF80BFFF, font));
num width = dx11.text_width("Привет, мир!", font);
num height = dx11.text_height("two\nlines", font);
num line = dx11.font_height(font);
# When replacing a font:
do(dx11.font_free(font));
```

`font(family,size)` returns a positive resource token or negative HRESULT.
Size is an integer pixel em size in 6..256; actual line height depends on the
font and is returned by `font_height`. Missing/invalid families are rejected
rather than silently substituted. Installed family names are case insensitive.
At most 32 fonts may be live; free unused fonts. Uninstall frees all fonts and
cached text automatically. Stale tokens fail, and font tokens belong to one DLL
load. Font creation, measurement and freeing are allowed outside a frame on
the owner thread; drawing requires the frame callback.

`text(x,y,caption,color,font)` renders at the upper-left position in client pixels.
UTF-8, Cyrillic, newlines, tabs, ampersands and straight-alpha color are supported.
Coordinates, alpha and scissor follow shapes. Empty text is a successful no-op.
`text_width(caption,font)` returns layout width; `text_height` returns layout height
including line spacing. Empty strings measure 0×0. Negative results are HRESULTs.
`number(x,y,value,color,font)` and `number_width(value,font)` support changing
signed 64-bit integers, including both extrema, without constructing a Bit string.

In the current DLL target, captions/family names are immutable string literals
or borrowed internal parameters. Public DLL exports still use the scalar ABI;
managed string locals, returned strings, interpolation and mutable strings remain
unsupported. Numbers can be dynamic. See [examples/text.bit](examples/text.bit).

GDI rasterizes grayscale masks offscreen; DX11 draws cached R8 textures, never
GDI text directly on the host window. Text preserves the host's pipeline state.
Each visible nonempty label uses one Draw. The LRU cache holds at most 64 labels
and 16 MiB of logical masks/UTF-8/UTF-16 data; driver allocations and temporary
GDI rasterization memory are additional. Input is limited to 16 KiB UTF-8 per
label; layout to 4096×4096 and at most 4 Mi pixels. Color emoji, font-file loading,
font styles/rotation, shaping beyond Windows DrawText behavior and glyph batching
are not provided. Fonts and masks are released on error, explicit font free, or
detach as appropriate. Shaders are embedded, with no runtime shader compiler.

The `--text` mode of Bit-lang's `tools/test_dx11.py` installs this package offline
and runs `tests/text.bit`: Cyrillic, two families/sizes, line/space metrics, integer
extrema, empty/invalid/oversized text, font limits/stale tokens, clipping, alpha,
LRU eviction, shader restoration, resize and 100 actual DLL load/unload cycles.
