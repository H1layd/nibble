# dx11 0.1.0

Direct3D 11 shapes inside a host application's `IDXGISwapChain::Present`.
This package is independent of `ui`. Build it into a Windows x64 DLL with Bit
0.1.5 or newer. The host loads the DLL and supplies its own swap chain and the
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

Before detaching, the host must stop and join **all** concurrent Present callers.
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

This first release hooks `Present`, not `Present1`. It has no text, textures,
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
