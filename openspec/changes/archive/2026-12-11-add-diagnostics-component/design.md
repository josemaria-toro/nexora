## Context
The component lives in `nexora/diagnostics/` (`activity.py`, `activity_context.py`, `activity_trace_flags.py`) and implements the W3C Trace Context identity model without any external tracing dependency. It uses `nexora.errors.TraceContextError` for validation failures.

## Goals / Non-Goals
Goals:
- Parse and write `traceparent` headers safely, carrying `tracestate` opaquely.
- Provide an `Activity` span usable in sync and async code with correct context isolation.

Non-Goals:
- Exporting spans, sampling decisions, or interpreting `tracestate` contents.
- Propagating the current activity into new threads automatically.

## Decisions
- `ActivityContext` is a frozen dataclass validated in `__post_init__` with regular expressions (lower-case hex, not all zeros), so an invalid identity cannot exist.
- `parse` raises `TraceContextError` with a fixed message and `from None`, and logs only a fixed warning, so untrusted header text never reaches exceptions or logs; `try_parse` wraps it for the "start a new trace" case.
- Only the recorded bit of the flags is kept; `tracestate` over 512 characters is discarded rather than rejected; later versions are read from their first four fields and always written back as version `00`.
- `Activity` uses a module-level `ContextVar` and a reset token, which gives per-task and per-thread isolation and correct restoration on nested exit or errors.
- Identifiers come from `secrets.token_hex` and are regenerated if all zeros.
- The clock is injectable (`clock` argument) for deterministic tests.
- Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- Threads start with no current activity; callers must use `contextvars.copy_context().run` to continue one.
- Silently discarding an oversized `tracestate` loses vendor data but protects against abuse.
- An `Activity` is single-use; reuse raises `RuntimeError`.

## Open Questions
None.
