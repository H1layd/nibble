# Package checks

Run from the repository root:

```sh
python3 tools/test_standard_packages.py --compiler /path/to/bitc
```

On an arm64 Mac this checks both native arm64 and x86-64 programs. It verifies:

- callback type rejection, assertions, closures, FIFO order, empty and repeated suites;
- eight intentional failures, continued execution, expected/actual diagnostics and exit 1;
- nested-run/registration guards;
- 10,000 callbacks without recursive traversal;
- `search`, `add test`, and compilation through a local offline index in paths with spaces;
- nested-project lock discovery, downloaded manifest files, pass/fail programs, stable lockfiles.

After the package commit exists, add `--revision FULL_SHA` to install its exact files
from a local Git snapshot rather than the working tree. No GitHub publication is needed.

Supplementary ownership probes on both macOS architectures found no registered
strings, objects, or cleanup frames after the suite and its callback/name arrays
were released. The globals are `test___callbacks`, `test___names`
after namespacing. This used the compiler repository's existing registry probe with
its output directed to a temporary directory, without modifying compiler sources.

JSON has not been implemented. Its required recursive record model is blocked by
the current compiler rejecting `map(Json)`/`mas(Json)` inside the `Json` declaration.
The requested `>> bool` syntax and `num`/`bool` names for package accessors also need
language work; ordinary custom `>> get(...)` on records already works. These are
separate compiler tasks, not changes to package files or the compiler in this worktree.

## ui

```sh
python3 tools/test_ui_package.py --compiler /path/to/bitc
python3 tools/test_ui_package.py --compiler /path/to/bitc --windows-host dtwin-wan --artifacts /tmp/bit-ui-artifacts
```

This installs `ui` and `test` through a temporary local offline index in paths with
spaces, checks cached manifest files/lock stability, and runs four suites on both
Mac architectures: BGRA byte order, clipping, line endpoints, Cyrillic glyphs,
press/release and drag-out clicks, persisted checkbox/slider state, duplicate IDs,
invalid inputs and shared-alias disposal. It then builds the installed native
window example for Windows. The desktop option starts a temporary interactive
scheduled task on the logged-in Windows console, captures the client image,
injects targeted mouse messages and verifies button, checkbox, slider and close.
It removes the remote test directory and task afterwards. No account password is
needed. Python/SSH are test dependencies, not runtime dependencies of `ui`.

Supplementary registry probes after `ui_surface.bit` released the test runner's
callback/name arrays and `ui___font` found no registered strings, objects or
cleanup frames on either Mac architecture. Pixel bytes are explicitly released
by every fixture. The native window's 100-cycle GDI/USER/resource checks live in
the compiler repository (`tools/test_window_windows.py`).

## Exact index snapshots and strx

`python3 tools/test_index.py --compiler /path/to/bitc` checks the manifest and
commit SHA of every version, installs the latest release of each package through
a temporary offline index, then builds/runs `use package` imports. The strx case
additionally installs test and runs `tests/strx_package.bit`: `shout("hi")` must
produce `HI!`, followed by three passing tests. web/proxy are installed with add
and compiled with bare package imports, rather than file paths. Old strx 0.1.0
remains in the index unchanged; 0.1.1 fixes its invalid free-function upper call.

Standalone test import and a run with no registrations are separate regressions.
The runner stores callbacks and names in arrays and releases the suite after run.

## encoding and svg

```sh
python3 tools/test_encoding_svg.py --compiler /path/to/bitc
```

This installs encoding/svg/test through a temporary offline index in paths with
spaces, checks cached manifest files and repeat installation, and runs four suites
per package on each native architecture. Encoding is compared with Python's Base64
and hex for empty, UTF-8, all-byte and deterministic random/boundary inputs. Strict
padding, unused trailing bits, invalid characters and byte ranges are covered.
SVG output is independently parsed as XML, including geometry, alpha and escaped
Unicode; tests cover shared aliases, clear and invalid operations.

`--revision FULL_SHA` tests exact local package snapshots after their source commit
exists. Python, Git and XML parsing are development tools, not package dependencies.

## term-ui, hash, webui and image

```sh
python3 tools/test_more_packages.py --compiler /path/to/bitc --stage all
```

Stages `term-hash`, `webui` and `image` can run separately. `--revision FULL_SHA`
installs the exact package files from a local commit. The tests use paths with
spaces, compare cached files and stable locks, and compile bare package imports
(including the explicit alias needed for term-ui).

- term-ui: frame/text clipping, aliases, widgets, invalid controls, key/mouse
  decoding and explicit terminal lifecycle with piped input. This does not claim
  a real terminal emulator/PTY or Windows VT console test.
- hash: SHA-256/HMAC/CRC32 known vectors, invalid inputs, input ownership and
  independent hashlib/hmac/zlib comparisons at padding, block and long-key boundaries.
- webui: markup and ids, a live loopback HTTP server, Unicode fields, fragmented
  requests, Host/Origin checks, invalid lengths/headers/forms/UTF-8, recovery and
  stop. A live browser additionally checked field edits, Greet, Fail and Stop.
- image: raster primitives/font, aliases and release, file failures, independent
  BMP/PPM bytes for several widths/padding cases and concurrent font initialization.

JSON is still deferred by the author until recursive records are supported.
The additions do not change the compiler/runtime or the existing web/proxy packages.
