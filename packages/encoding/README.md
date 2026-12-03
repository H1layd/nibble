# encoding 0.1.0

Base64 and hexadecimal on managed byte arrays, written in bit. No external tools,
OS-specific APIs, native extensions or package dependencies. Apache-2.0.

```sh
bitc add encoding
```

```bit
use encoding;
host {
    string encoded = encoding.base64_encode("hello" >> bytes);
    print(encoded);                         # aGVsbG8=
    mas data = encoding.base64_decode(encoded);
    print(encoding.hex_encode(data));       # 68656c6c6f
    print(data >> text(0, data >> sz));      # hello
}
```

## API

| Function | Input | Result |
|---|---|---|
| `base64_encode(data)` | `mas(num)` bytes | padded standard Base64 `string` |
| `base64_decode(text)` | `string` | decoded `mas(num)` |
| `hex_encode(data)` | `mas(num)` bytes | lowercase hexadecimal `string` |
| `hex_decode(text)` | `string` | decoded `mas(num)` |

A byte array contains integers in **0..255**. It supports all byte values, including
zero, and is automatically released with normal array ownership. These functions
do not allocate raw `bytes`; callers do not need `free`. Convert a string with
`text >> bytes`; this yields its UTF-8 bytes. `array >> text(0, array >> sz)` decodes
the entire array when it actually contains text. Binary output need not be UTF-8.
Inputs are not modified; outputs are new arrays/strings. Empty input gives empty
output. Custom method syntax also works: `data >> encoding.hex_encode`.

## Strict decoding

Base64 uses `A-Z a-z 0-9 + /`, always with the necessary `=` padding. Decoding
rejects missing/excess/misplaced padding, nonzero unused trailing bits, whitespace,
non-ASCII characters and the URL-safe `-`/`_` alphabet. For example `Zg==` is valid,
`Zh==` is rejected even though a permissive decoder could ignore its trailing bits.
This package does not implement MIME wrapping or Base64url.

Hex decoding accepts uppercase or lowercase ASCII hex digits. It requires an even
number of digits; spaces, separators, `0x` prefixes and odd lengths are rejected.
Encoding rejects array elements outside 0..255. Errors have an `encoding:` prefix
and are recoverable:

```bit
use encoding;
host {
    recover { mas data = encoding.base64_decode("invalid"); }
    else { print(term >> error); }
}
```

## Checks

`python3 tools/test_encoding_svg.py --compiler /path/to/bitc` in the nibble repository
installs through an isolated offline index, tests both Mac architectures or the
native architecture on other systems, and checks canonical vectors, UTF-8, every
byte value and boundary lengths against Python's Base64/hex implementations.
Python is only a development check, not a package dependency.
