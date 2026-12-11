## Context
`nexora.core` has no dependencies on other components except `nexora.errors` (`TypeCastError`, a `BaseError` with code `type_cast`). Other components use `Convert` to turn configuration or request values (typically text) into typed values, and `IdentifierGenerator` to assign identifiers to their data.

## Goals / Non-Goals
Goals:
- Predictable, strict conversion with a single error type.
- Identifiers that sort by creation order within a process.

Non-Goals:
- Nested lists, dicts, sets, bytes, dates or other target types.
- Ordering of identifiers across processes beyond millisecond precision.
- Instances or configuration: both classes are static-only.

## Decisions
- Both `Convert` and `IdentifierGenerator` are stateless namespaces of static methods (the generator keeps class-level shared state guarded by a `threading.Lock`).
- `Convert.to` dispatches on the target type to `to_*` methods; `to_list` calls back into `to` for each item, with nested lists explicitly rejected.
- Failures are created through one private helper that logs a WARNING with only the reason and raises `TypeCastError`; values are never put in messages or logs, to avoid leaking secrets. A DEBUG record with the target type is logged per conversion.
- Booleans are excluded from numeric conversions (bool is a subclass of int in Python) to avoid surprising results.
- Real numbers become `Decimal` through `str()` to avoid binary noise.
- UUID7 follows RFC 9562 with a 12-bit counter (rand_a) used as monotonic sequence. The counter starts at a random value below half of its range for each new millisecond; on overflow the stored millisecond is advanced by one. If the clock does not advance (same ms or backwards), the stored millisecond is kept and the counter increments, so ordering is preserved.
- Deltas: 9 (within the limit of 10).

## Risks / Trade-offs
- Strictness (for example `1.0` is not a boolean, `"1.5"` is not an integer) can reject values that other libraries would accept.
- Comma-separated list parsing cannot express items that contain commas; JSON form must be used for that.
- Under sustained generation beyond 4096 ids per millisecond the embedded timestamp runs ahead of the real clock.
- Ordering across processes is only to the millisecond.

## Open Questions
None.
