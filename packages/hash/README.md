# hash 0.1.0

SHA-256, HMAC-SHA-256 and IEEE CRC32 implemented in bit. No external tools, native
extensions or package dependencies. Apache-2.0. SHA-256 is adapted from Bit's own
native backend (revision e3da237); the package contains its complete implementation.

```sh
bitc add hash
```

```bit
use hash;
host {
    print(hash.sha256("abc" >> bytes));
    print(hash.hmac_sha256("key" >> bytes, "message" >> bytes));
    print(hash.crc32("123456789" >> bytes) >> hex(8));
}
```

| Function | Result |
|---|---|
| `sha256(data)` | 64 lowercase hex characters |
| `sha256_bytes(data)` | managed array of 32 digest bytes |
| `hmac_sha256(key,data)` | 64 lowercase hex characters; key first |
| `crc32(data)` | unsigned 32-bit value stored in num |

Inputs are `mas(num)`, with each byte in 0..255, including zeros. Strings convert
with `text >> bytes` (UTF-8). No input is changed; results are independent. Empty
inputs are supported. Invalid elements raise a recoverable `hash:` error.
All memory is managed; callers do not need free. Calls share no mutable hash state
and can run concurrently over inputs that are not being changed.

These are one-shot operations, not streaming file hashing: SHA-256 copies/pads its
input, so memory is proportional to input size. No file reads or OS randomness are
performed. HMAC follows the 64-byte SHA-256 block/key rules; long keys are hashed.
CRC32 uses reflected polynomial 0xEDB88320, initial/final XOR 0xFFFFFFFF, matching
ZIP/zlib CRC32. CRC32 is a checksum; it is not an authentication algorithm.
There is no password hashing, encryption, key storage, or constant-time comparison API.

## Checks

`python3 tools/test_more_packages.py --compiler /path/to/bitc --stage term-hash`
checks known SHA/HMAC/CRC vectors, empty/binary input, invalid bytes and ownership,
then compares padding/block/key boundaries against Python hashlib, hmac and zlib.
Python is only a development dependency. Normal hash operations run entirely in bit.
