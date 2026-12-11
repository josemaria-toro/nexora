## Context
`nexora/core/convert.py` converts with `float`, `int`, `Decimal`, `str` and `json.loads`, and only catches the most common exception of each. The configuration provider relies on `TypeCastError` being the only failure.

## Goals / Non-Goals
Goals:
- `TypeCastError` is the only exception a conversion raises for any input.
- Non-finite numbers never come out of `to_float` or `to_decimal`.
- Integer text follows a strict ASCII grammar.

Non-Goals:
- Limiting the length of the text to convert.
- Rejecting non-finite values in `to_string`.

## Decisions
- Every conversion that calls a built-in parser or formatter catches `ValueError`, `OverflowError` and `RecursionError` (and `InvalidOperation` for `Decimal`) and raises `Convert._error` with the usual generic message.
- `to_float` and `to_decimal` check `math.isfinite` and `Decimal.is_finite()` on the result, so `1e999` (infinite as a float) is also rejected.
- `to_integer` validates the stripped text with the pattern `[+-]?[0-9]+` before calling `int`.
- Deltas: 4 (within the limit of 10): three modified requirements and one added.

## Risks / Trade-offs
- Settings that used `nan`, `inf` or digit separators now fail with `TypeCastError`; they were never meaningful values.

## Open Questions
None.
