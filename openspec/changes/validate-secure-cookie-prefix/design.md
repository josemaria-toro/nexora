## Context
`SessionOptions.__post_init__` validates durations and the cookie name and SameSite, but not the browser rules of the cookie name prefixes.

## Goals / Non-Goals
Goals:
- Fail fast at configuration time instead of a silent login loop.

Non-Goals:
- Validating the other `__Host-` requirements (`Path=/`, no `Domain`), which the router already controls.
- Changing the defaults.

## Decisions
- The check is case-sensitive on the prefixes `__Host-` and `__Secure-`, as cookie prefixes are case-sensitive in the specification.
- The message names the option (`cookie_secure`) and the prefix rule, never the cookie name value.
- Deltas: 1 (within the limit of 10).

## Risks / Trade-offs
- Local HTTP setups that kept the default name with `cookieSecure=false` now fail at startup; this is intended and the message tells how to fix it.

## Open Questions
None.
