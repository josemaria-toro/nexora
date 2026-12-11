## Why
A review of the OAuth component found six weaknesses in how sessions and logins are handled:
- The callback does not check again that the application is enabled, so a login started before an application was disabled still becomes an `ACTIVE` session (#17).
- `UserIdentity.email` takes the unverified `email` claim or the mutable `preferred_username`, which an application can trust as a verified address (#19).
- A huge or infinite `expires_in` raises `OverflowError`, reported as an internal error instead of an identity provider error (#20).
- `SessionOptions` accepts an `activity_interval` that is not shorter than `idle_timeout`, so the idle expiration silently never slides (#21).
- A session without a refresh token hands an expired access token to the application with no way to detect it (#22).
- Rejected logins, rejected sessions, logins and logouts leave no INFO/WARNING record (#31).

## What Changes
- The callback invalidates the login and redirects with `INVALID_CLIENT` when the application is disabled.
- The email is only the `email` claim and is documented as informational.
- `expires_in` is bounded (at most 24 hours) and `OverflowError` is handled as an unexpected response.
- `SessionOptions` rejects an `activity_interval` above half of `idle_timeout`.
- `UserSession` exposes `access_token_expires_at`.
- Rejections are logged at WARNING and logins, logouts and session closings at INFO, with DEBUG entry traces, never with secrets.

## Impact
- Affected capabilities: `oauth-entra-id` (2 modified, 2 added requirements) and `oauth-sessions` (2 modified, 1 added).
- Affected code: the Entra ID client and router, the session middleware, service and options, `UserSession`, their tests and the project documents.
- Behaviour change: `preferred_username` is no longer used as an email; an `activity_interval` above half of `idle_timeout` is a `ConfigurationError`.
- Closes #17, #19, #20, #21, #22 and #31.
