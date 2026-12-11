## Why
`ActivityContext.parse` keeps any inbound `tracestate` of up to 512 characters verbatim and exposes it through `trace_state` for re-sending. Control characters, CR/LF or non-ASCII text are therefore stored and can cause header injection, log forging, or rejection by downstream tracers when a service copies the value to an outgoing header or log line (issue #15).

## What Changes
- `ActivityContext.parse` validates the `tracestate` text against the W3C Trace Context grammar (printable ASCII list members `key=value`, at most 32 members, valid key and value shapes) and discards it (`None`) when invalid, without failing, as is already done for length.
- A valid `tracestate` is still carried unchanged.

## Impact
- Capability: `diagnostics` (modifies requirement "Opaque trace state").
- Code: `nexora/diagnostics/activity_context.py`; tests in `tests/diagnostics/test_activity_context.py`.
- Docs: changelog in `docs/project.en.md` and `docs/project.es.md`.
- Behaviour change: a `tracestate` that does not follow the grammar is now dropped instead of carried.
