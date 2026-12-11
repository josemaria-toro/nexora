## Why
The `core` component holds the base utilities shared by the other components: loose-to-typed value conversion and time-ordered unique identifier generation. Its behaviour is implemented and tested but not yet specified. This change records it as the `core` capability.

## What Changes
- Document `Convert.to` as the dispatcher that converts a value to `str`, `int`, `float`, `bool`, `Decimal`, an `Enum` subclass or a `list` of those, and rejects other types.
- Document the scalar converters (`to_string`, `to_integer`, `to_float`, `to_decimal`, `to_boolean`).
- Document `Convert.to_enum` and `Convert.to_list`.
- Document the error and logging contract (`TypeCastError`, no value leakage).
- Document `IdentifierGenerator.uuid7` (UUID version 7, strictly increasing, thread-safe, clock-regression safe).
- Document the public exports of `nexora.core`.

## Impact
- Capabilities: `core`
- Affected code: `nexora/core/`, `tests/core/`
