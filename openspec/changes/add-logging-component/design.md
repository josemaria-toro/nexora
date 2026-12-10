## Context
`nexora.logging` integrates with the standard `logging` library instead of replacing it. Writers are `logging.Handler` subclasses, so any code using `logging.getLogger(...)` can reach them. The trace context comes from `nexora.diagnostics.Activity.current()`, and configuration errors use `nexora.errors.ConfigurationError`.

## Goals / Non-Goals
Goals:
- One line per record, built from a configurable template, with trace identifiers.
- Options that are validated at creation, so an invalid set cannot exist.
- Failures when writing never reach the code that logs.

Non-Goals:
- Multi-process safe file writing (documented as unsupported).
- Structured (JSON) output, compression or retention of rotated files.
- Recording traces of its own, since they would re-enter the handler.

## Decisions
- Template method: `BaseLogger[O: BaseLoggerOptions]` (generic, `logging.Handler` plus `ABC`) implements filtering, formatting and error handling; subclasses implement only `_write(record, line)`.
- Options are `@dataclass(frozen=True)` and validate in `__post_init__`; subclasses extend the options and call `super().__post_init__()`.
- The format is a `str.format` template limited to a fixed set of placeholders, and it is checked by a trial formatting with dummy values.
- Line breaks of the message and logger name are escaped to keep one record per line; tracebacks and stack info are appended after the line.
- `emit` catches every exception and delegates to `handleError`, per the `logging` convention.
- `ConsoleLogger` reads `sys.stdout` and `sys.stderr` at write time when no stream is configured, so redirections are honoured.
- `FlatFileLogger` tracks the file size in memory and rotates by renaming to `<stem>.<n><suffix>`, where n is the highest existing number plus one; a failed rotation is reported and writing continues in the current file.
- Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- The in-memory size is not refreshed if another process writes the file, hence the single-writer restriction.
- Rotated files are never deleted, so disk use grows without bound.
- `attach` lowers the target logger level but `detach` does not restore it.

## Open Questions
None.
