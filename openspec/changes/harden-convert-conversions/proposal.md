## Why
`Convert` promises that every failure raises `TypeCastError`, but some inputs leak other exceptions: an integer above the float range raises `OverflowError`, an integer of more than 4300 digits raises `ValueError` when turned into text, and a JSON list nested very deeply raises `RecursionError`. Callers that only handle `TypeCastError`, such as the configuration provider, then fail unexpectedly. In addition, `to_float` and `to_decimal` accept `nan`, `inf` and `sNaN`, which silently disable comparisons, and `to_integer` accepts underscores and non-ASCII digits.

## What Changes
- Convert `OverflowError`, `ValueError` and `RecursionError` raised while converting into `TypeCastError`.
- Reject non-finite results in `to_float` and `to_decimal`.
- Accept in `to_integer` only text made of an optional sign and ASCII digits.

## Impact
- Affected spec: `core` (three modified requirements and one added).
- Affected code: `nexora/core/convert.py`, tests in `tests/core/`, `docs/project.en.md` and `docs/project.es.md`.
- Behaviour change: `"nan"`, `"inf"`, `"1e999"`, `"NaN"`, `"Infinity"`, `"1_0"` and non-ASCII digits are no longer accepted.
