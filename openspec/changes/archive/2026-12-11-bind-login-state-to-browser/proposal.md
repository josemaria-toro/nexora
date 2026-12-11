## Why

The callback of the login finds the pending session only by the hash of the `state` query parameter. Nothing ties the pending session to the browser that started the login, so whoever holds a valid `code` and `state` pair can make any browser complete that login and receive its session cookie (RFC 6749 section 10.12).

## What Changes

- `/login` generates a random browser binding value, stores only its SHA-256 in the pending session (new column `browser_binding_hash`, required for a pending session by the constraint `pending_has_login_data`) and sets it in a short-lived `HttpOnly` cookie scoped to the callback path, with `SameSite=Lax` and `Secure` according to the session options.
- `/callback` requires that cookie, compares its hash with the stored one in constant time before the code is exchanged, answers `400` `INVALID_STATE` and logs a warning when it is missing or different, and deletes the cookie in every answer.
- Activating a session clears the binding hash together with the rest of the login data.

## Impact

- Capabilities: `oauth-sessions` and `oauth-entra-id`.
- Code: `SessionModel`, `SessionsRepository`, `SessionService`, `LoginStart` and `OAuthEntraIDRouter`.
- Database: new nullable column `sessions.browser_binding_hash` and a stricter `pending_has_login_data` check; logins pending during the deployment have no binding and are rejected, so those users only have to start again.
- Documentation: changelog entry in `docs/project.en.md` and `docs/project.es.md`.
