# datetime 0.1.0

Gregorian dates with second precision, UTC or a fixed offset. Pure Bit arithmetic;
no system clock, timezone database, locale, subprocess or OS date functions.

```bit
use datetime;
host {
    all value = datetime.parse("2026-12-03T18:30:00+03:00");
    num seconds = value >> to_unix;
    print(datetime.from_unix(seconds, 0) >> format);
}
```

- `from_unix(seconds, offset_minutes) -> DateTime` converts whole POSIX seconds
  from 1970-01-01T00:00:00Z to civil fields with a chosen fixed offset.
- `to_unix(DateTime) -> num` converts validated civil fields to POSIX seconds.
- `parse(string) -> DateTime` reads the whole-second RFC3339 subset below.
- `format(DateTime) -> string` writes canonical `YYYY-MM-DDTHH:MM:SSZ` or
  `YYYY-MM-DDTHH:MM:SS+HH:MM` / `-HH:MM`.

DateTime fields: `year`, `month`, `day`, `hour`, `minute`, `second`,
`offset_minutes`, in that constructor order. Years are 1..9999; offsets are
integer minutes in -840..840 (inclusive ±14:00). Month/day and clock fields are
validated on parse, format and to_unix, including manually constructed/mutated
records. Invalid data fails through recover.

Parsing accepts `T`/`t`, `Z`/`z`, or a signed offset, and ASCII digits. Whitespace,
missing offsets, fractions, leap seconds, invalid dates and larger offsets are
rejected. `+00:00` formats as `Z`; RFC3339's unknown-offset `-00:00` is rejected
because this model represents known fixed offsets only.

The calendar is proleptic Gregorian, including before 1582. Each POSIX day has
86400 seconds; leap seconds and historical calendar transitions are not modeled.
Negative timestamps are supported. The supported range concerns **local civil
fields**: UTC seconds can lie beyond UTC year 1/9999 by the selected offset.
At offset zero the range is -62135596800..253402300799. Overflowing/extreme input
is rejected before offset arithmetic. Conversion finds the year by binary search;
its work does not grow with the timestamp distance from 1970.

There is no DST, IANA zone lookup, local-zone inference, locale formatting, clock
reading or fractional-second rounding. Reference: [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339).
