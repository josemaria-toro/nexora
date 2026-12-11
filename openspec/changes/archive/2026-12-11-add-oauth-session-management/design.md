## Context
`nexora.oauth` is split in two changes. This one covers the provider-independent part: persistence of applications and sessions, the session lifecycle, the cleanup process and the ASGI middleware that protects routes. The provider-specific login flow is described in `add-oauth-entra-id-login`.

## Goals / Non-Goals
- Goals: describe how sessions are created, authenticated, extended, refreshed, invalidated and deleted, and how the middleware exposes the authenticated user to the application.
- Non-Goals: the identity provider protocol, the login, callback and logout endpoints, database migrations, and the generic persistence, cryptography and configuration components.

## Decisions
- Secrets at rest: the cookie value, state and nonce are stored as SHA-256 hex digests; the code verifier and tokens are encrypted with a `BaseCipher`. Database check constraints (`pending_has_login_data`, `active_has_user_data`, `status_values`) enforce the shape of each status.
- One table, three statuses (`PENDING`, `ACTIVE`, `INVALIDATED`) in `SessionModel`; `unique` on `state_hash` and `token_hash`.
- `SessionService` holds the rules and `SessionsRepository` (a `BaseRepository`) only flushes; the caller owns the transaction through `UnitOfWork`. A `clock` callable is injectable for tests.
- Invalidation is a soft state; rows are physically removed later by `delete_expired`, run by `SessionCleanup` (async context manager with a periodic task).
- Refresh concurrency: `lock_for_refresh` uses `SELECT ... FOR UPDATE SKIP LOCKED`, so only one request refreshes a session; this is the only place a transaction stays open during a call to the provider.
- Options are frozen dataclasses validated in `__post_init__` (raising `ConfigurationError`) with `from_configuration` readers over a `BaseConfigurationProvider`.
- The middleware is a pure ASGI class; the authenticated `UserSession` is stored in `scope["state"]` and read with `UserSession.of(request)`.
- Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- The refresh holds a row lock while calling the provider; a slow provider delays only the requests that hold the lock, the others continue with the current token.
- SQLite ignores `SKIP LOCKED`, so the lock scenario is only exercised against PostgreSQL.
- `activity_interval` reduces writes at the cost of a coarser idle expiration.
- The cleanup deletes with strict comparison (`<`), authentication treats `<=` as expired, so a row can be rejected for a moment before it can be deleted.

## Open Questions
None.
