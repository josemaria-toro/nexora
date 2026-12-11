## Context
The router, the client, the middleware, the service and `SessionOptions` of `nexora.oauth` are in place. The review findings are small and independent but all touch the session and login handling, so one change covers them.

## Goals / Non-Goals
Goals:
- Close the six findings without changing the database schema.
- Keep the no-secrets rule in answers and logs.

Non-Goals:
- A verified-email flag (the provider offers no reliable claim without optional claims).
- Invalidating sessions whose access token expired: the application decides (the "expose" option of #22).
- Sanity checks of `refresh_window`.

## Decisions
- #17: after `select`, a disabled application invalidates the pending login and the callback redirects to the `error_url` with `INVALID_CLIENT`, before the provider is called.
- #19: the email is the `email` claim only; the docstrings of `UserSession` and `EntraIdClient` state that it is informational and that the subject is the identifier.
- #20: `_tokens` catches `OverflowError` and rejects a lifetime above `MAX_TOKEN_LIFETIME` (24 hours) with the fixed `IdentityProviderError` message.
- #21: `SessionOptions` requires `activity_interval * 2 <= idle_timeout`.
- #22: `UserSession.access_token_expires_at` (optional, last field) carries the stored expiration, or the new one after a refresh; `SessionService.access_token_expires_at` returns it in UTC.
- #31: WARNING for rejections with error code, application id and client address (`%r`, as it can come from a header); INFO for activation, logout and sessions closed; DEBUG entry traces. State, code, nonce, cookies, tokens, client ids and redirect URLs are never logged.

Deltas: 8 (within the limit of 10).

## Risks / Trade-offs
- An existing configuration with an `activity_interval` above half of the idle timeout now fails at start; before, it was silently broken.
- An application that relied on `preferred_username` as email now gets none.
- The client address in the warnings is personal data; it is already stored in the pending session.

## Open Questions
None.
