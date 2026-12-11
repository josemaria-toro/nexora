## Context

A pending session is created by `SessionService.start_login` and found by `SessionService.find_pending` from the `state` of the callback. The PKCE verifier lives on the server, so it does not bind the callback to the user agent either.

## Goals / Non-Goals

**Goals:**
- Only the browser that called `/login` can complete that login.
- The binding value is never stored in the clear, logged or returned in a body.

**Non-Goals:**
- Comparing the client IP address (it can change legitimately between the steps of a login).
- Changing the session cookie or the error codes.

## Decisions

- The binding is a random `secrets.token_urlsafe(32)` value created by `start_login`, returned once in `LoginStart.browser_binding` (excluded from `repr`) and stored as SHA-256 in `sessions.browser_binding_hash`.
- The column is nullable (an active session has none) and the check `pending_has_login_data` requires it for `PENDING` sessions.
- The cookie is named `login-binding`, is `HttpOnly`, `SameSite=Lax` (the callback is a top-level navigation from the provider), `Secure` as `SessionOptions.cookie_secure`, has no `Domain`, `Max-Age` equal to `login_timeout` and path `{prefix}/callback`. The `__Host-` prefix is not used because it forces path `/`.
- `SessionService.binding_matches` compares hashes with `hmac.compare_digest` and logs a WARNING (without values) when the cookie is missing or different.
- The router checks the binding right after finding the pending session and before the code exchange, answers the existing `INVALID_STATE` and does not invalidate the login, so a third party that only knows a `state` cannot cancel the login of its owner.
- The callback deletes the binding cookie in every answer.
- Deltas: 4 (within the limit of 10).

## Risks / Trade-offs

- A browser that blocks cookies cannot log in; the session cookie already needs them.
- Logins that were pending during the deployment fail once with `INVALID_STATE`.

## Open Questions

None.
