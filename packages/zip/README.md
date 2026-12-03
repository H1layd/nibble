# zip 0.1.0

ZIP32 in pure Bit: read Store and raw Deflate, write Store. No archive utilities,
foreign libraries or filesystem extraction. Methods operate on borrowed `bytes`.

```bit
use zip;
host {
    file source = "input.zip";
    bytes archive = source >> load;
    for entry in zip.list(archive) { print("{entry >> filename}: {entry >> size_bytes}"); }
    bytes content = zip.read(archive, "hello.txt", 1048576);
    print(content >> text);
    do(content >> free);
    do(archive >> free);
}
```

- `list(bytes) -> mas(Entry)` checks directory/local headers, ranges, names and
  supported features. It does not decompress or verify file CRCs. Entries contain
  `filename`, `size_bytes`, `compressed_bytes`, `method` (0/8), `crc`, `offset`,
  `flags`, `data_offset`. Metadata owns its strings and outlives the input buffer.
- `read(bytes, name, max_bytes) -> bytes` returns an independent owned buffer.
  The mandatory nonnegative limit is checked before allocation; decoding also
  checks every output boundary, declared size, back-reference and CRC32. A missing
  entry, invalid archive or exceeded limit fails through recover. Partial output
  is freed before rethrowing a failure.
- `pack(mas(Item)) -> bytes`, where `Item(filename, data)` borrows each payload,
  writes an independent archive. Entry order follows the array; names are UTF-8,
  timestamps are always 1980-01-01 00:00:00, compression is Store, and output is
  deterministic. At most 65535 entries; 32-bit sizes/offsets below 0xFFFFFFFF.

Free every successful read/pack result once, and free input buffers separately.
Items never take ownership of their payloads. Do not free or mutate borrowed
buffers/arrays concurrently with an operation. Managed metadata needs no free.

Names must be nonempty relative paths with `/` separators. Empty components,
`.`/`..`, backslashes, colons, NUL and ASCII controls are rejected. A final `/`
marks an empty directory. Duplicate names are rejected by exact UTF-8 bytes.
Non-ASCII names require the UTF-8 flag and valid scalar encoding; legacy
code-page names are unsupported. Names are not Unicode-normalized.

Deflate supports stored, fixed and dynamic blocks, including overlapping copies
and data descriptors with or without a signature. ZIP64, encryption, multi-disk,
other compression methods, executable prefixes, and extra records between the
central directory and end record are unsupported. Unknown ordinary extra fields
are bounded and skipped; ZIP64 extra fields are rejected. Comments are accepted.
The output limit covers the selected payload, not the already supplied archive
or its managed directory metadata. Nothing is written to disk unless the caller
explicitly saves a buffer; no permissions, symlinks or archive paths are applied.

Format references: [PKWARE APPNOTE](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)
and [RFC 1951](https://www.rfc-editor.org/rfc/rfc1951).
