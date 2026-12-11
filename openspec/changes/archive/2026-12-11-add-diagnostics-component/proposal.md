## Why
Nexora services need to correlate work across components and across process boundaries. The diagnostics component provides W3C Trace Context identities (`traceparent` / `tracestate`) and a per-execution-context "current activity", so requests can continue an incoming trace and propagate it onward. This change retroactively specifies the already implemented behaviour.

## What Changes
- Add `ActivityTraceFlags`, an `IntFlag` with `NONE` and `RECORDED`.
- Add `ActivityContext`, an immutable, validated span identity with `parse`, `try_parse` and `to_traceparent`.
- Add `Activity`, a context-manager span with parent/child relationships, timing and `Activity.current()`.
- Raise `TraceContextError` for invalid identifiers or headers, without leaking header text.
- Isolate the current activity per asyncio task and per thread using `contextvars`.

## Impact
- Capabilities: `diagnostics`
- Affected code: `nexora/diagnostics/`, `tests/diagnostics/`
