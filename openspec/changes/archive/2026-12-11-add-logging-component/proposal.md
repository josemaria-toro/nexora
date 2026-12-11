## Why
Components of nexora need a uniform way to emit log records that carry the trace context of the current `Activity` (trace, parent span and span identifiers). The `logging` component provides handlers for the standard `logging` library that do this, with validated immutable options. This change retroactively specifies the behaviour already implemented.

## What Changes
- Add `BaseLoggerOptions`, a frozen and validated dataclass with `enabled`, `min_severity` and `format`.
- Add `BaseLogger`, an abstract `logging.Handler` that builds one line per record, with `attach` and `detach`.
- Add `ConsoleLogger` and `ConsoleLoggerOptions`, which write to standard output or standard error.
- Add `FlatFileLogger` and `FlatFileLoggerOptions`, which write to a text file with size-based rotation.
- Export all public classes from `nexora.logging`.

## Impact
- Capabilities: `logging`
- Affected code: `nexora/logging/`, `tests/logging/`
