## Context
`ActivityContext.parse` only checks the length of `tracestate` (<= 512 characters). The value is later exposed through `Activity.trace_state` and may be copied to outgoing headers or logs.

## Goals / Non-Goals
Goals:
- Never carry a `tracestate` that violates the W3C grammar or its limits.
- Keep the lenient behaviour: an invalid value is discarded, never an error.

Non-Goals:
- Interpreting, reordering or truncating members.
- Rejecting the request or the `traceparent` because of a bad `tracestate`.

## Decisions
- The text is validated after the length check (so the regex only sees <= 512 characters) and carried unchanged when valid.
- It is split on `,` and must have 1 to 32 members; optional whitespace (space or tab) around each member is allowed, as in the W3C list grammar.
- Each member must match `key=value`: a simple key (`[a-z][a-z0-9_\-*/]{0,255}`) or a multi-tenant key (`tenant@system`, tenant `[a-z0-9][a-z0-9_\-*/]{0,240}`, system `[a-z][a-z0-9_\-*/]{0,13}`); a value of 1 to 256 printable ASCII characters (0x20-0x7e) excluding `,` and `=`, not ending in a space.
- Duplicate keys are not checked (receivers are told to be lenient); the whole value is discarded on the first invalid member.
- A warning is logged when a value is discarded; the text itself is never logged.
- Deltas: 1 (within the limit of 10).

## Risks / Trade-offs
- A tracestate with one bad member is dropped entirely instead of being partially kept; this is the safe choice for propagation.

## Open Questions
None.
