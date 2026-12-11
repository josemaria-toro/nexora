# oauth-sessions Specification

## Purpose

Provide server-side sessions identified by an opaque cookie: persistence of applications and sessions, the session lifecycle with token refresh, a periodic cleanup of expired sessions and a middleware that protects requests.

## Requirements

### Requirement: Session and application persistence
The system SHALL persist applications (`ApplicationModel`), their allowed origins (`ApplicationDomainModel`) and sessions (`SessionModel`, status `PENDING`, `ACTIVE` or `INVALIDATED`). The database MUST reject an unknown status, a pending session without login data (state hash, nonce hash, encrypted code verifier or browser binding hash) and an active one without user data, and MUST NOT allow deleting an application that has sessions.

#### Scenario: Active session without user data is rejected
- **WHEN** an `ACTIVE` session is stored without a token hash, subject, access token or access token expiration
- **THEN** the repository raises `ConflictError`

#### Scenario: Pending session without login data is rejected
- **WHEN** a `PENDING` session is stored without a state hash, nonce hash, encrypted code verifier or browser binding hash, or a session is stored with an unknown status
- **THEN** the repository raises `ConflictError`

#### Scenario: Application with sessions
- **WHEN** an application that has sessions is deleted
- **THEN** the database refuses with an integrity error, whereas deleting an application without sessions also deletes its origins

#### Scenario: Application lookup
- **WHEN** `find_by_client_id` is called with a known and then an unknown identifier
- **THEN** it returns the application for the first and `None` for the second

#### Scenario: Origin lookup is exact
- **WHEN** `exists` is called with an origin registered for another application, with a different port or with an unregistered host
- **THEN** it returns false, and true only for the exact origin of that application

### Requirement: Login start without storing secrets
`SessionService.start_login` SHALL create a `PENDING` session expiring after `login_timeout` and return a `LoginStart` with the random state, nonce, PKCE verifier and browser binding. The database MUST keep only the SHA-256 of the state, nonce and binding and the encrypted verifier, none in the `repr`. `binding_matches` SHALL compare in constant time. It SHALL raise `RateLimitError` when the IP has `max_pending_logins_per_address` unexpired pending sessions.

#### Scenario: Pending session created
- **WHEN** `start_login` is called
- **THEN** a `PENDING` session exists with the redirect URL and IP, none of the returned values is stored in the clear, `state_hash` is the SHA-256 of the returned state, and `code_verifier(session)` returns the returned verifier

#### Scenario: Fresh credentials
- **WHEN** `start_login` is called twice
- **THEN** the two states, nonces, bindings and code verifiers differ, and each verifier has at least 43 characters

#### Scenario: Pending lookup and expiry
- **WHEN** `find_pending` is called with an unknown state, with the state after `login_timeout` has passed, or after the session is no longer `PENDING`
- **THEN** it returns `None`, whereas within the login duration it returns the session

#### Scenario: Nonce comparison
- **WHEN** `nonce_matches` is called with the original nonce, and then with a different one
- **THEN** it returns true for the first and false for the second

#### Scenario: Binding comparison
- **WHEN** `binding_matches` is called with the original binding, with a different one, with an empty one and with `None`
- **THEN** it returns true only for the first, and the others log a warning that contains no secret

#### Scenario: Representation hides secrets
- **WHEN** a `LoginStart` is converted with `repr`
- **THEN** it contains neither the state, the nonce, the code verifier nor the binding

#### Scenario: Limit of pending logins per address
- **WHEN** an address has as many unexpired pending sessions as the limit and `start_login` is called for it
- **THEN** `RateLimitError` is raised, no session is created, a WARNING without state, nonce, verifier or binding is logged, and another address is not affected

#### Scenario: The limit frees up
- **WHEN** a pending login of the address is activated or `login_timeout` passes
- **THEN** `start_login` succeeds again for that address

### Requirement: Session activation and authentication by cookie
`SessionService.activate` SHALL turn a pending session into an `ACTIVE` one, clear its login data and return a new opaque cookie value of which only the SHA-256 is stored. `authenticate` SHALL return the session only when it is `ACTIVE` and not expired, otherwise `None`. `touch` SHALL extend the idle expiration, at most once per `activity_interval`.

#### Scenario: Activation
- **WHEN** a pending session is activated
- **THEN** its status is `ACTIVE`, its state hash, nonce hash and verifier are cleared so `find_pending` no longer finds it, the idle expiration is the earlier of `idle_timeout` and the absolute expiration, and the returned cookie (not stored in the clear) authenticates it

#### Scenario: Unknown, expired or invalidated cookie
- **WHEN** `authenticate` receives an unknown cookie value, or the session is idle-expired, absolute-expired (even if touched meanwhile) or `INVALIDATED`
- **THEN** it returns `None`

#### Scenario: Tokens are decrypted on demand
- **WHEN** `access_token` and `refresh_token` are called on an activated session
- **THEN** the stored values are encrypted, the calls return the original tokens, and `refresh_token` returns `None` if none was stored

#### Scenario: Touch after the interval
- **WHEN** `touch` is called once `activity_interval` has passed since the last activity
- **THEN** `last_activity_at` is updated and the idle expiration becomes now plus `idle_timeout`, never beyond the absolute expiration

#### Scenario: Touch within the interval
- **WHEN** `touch` is called before `activity_interval` has passed
- **THEN** the session is not modified

### Requirement: Token refresh primitives
`needs_refresh` SHALL be true when the access token expires at or before `refresh_window` from now, false when it has no expiration. `lock_for_refresh` SHALL return the active session locked for the transaction, or `None` when it is missing, not active or locked by another transaction. `store_tokens` SHALL replace the access token and its expiration and record `last_refreshed_at`, keeping the previous refresh token when none is given.

#### Scenario: Refresh needed
- **WHEN** the access token expires exactly at, or sooner than, `refresh_window` from now
- **THEN** `needs_refresh` returns true, and false while more time remains or when the session has no access token expiration

#### Scenario: Refresh token kept
- **WHEN** `store_tokens` is called with `refresh_token=None`
- **THEN** the stored refresh token is unchanged, the access token is replaced, `last_refreshed_at` is now and `needs_refresh` is false

#### Scenario: Refresh token replaced
- **WHEN** `store_tokens` is called with a new refresh token
- **THEN** the stored refresh token is the new one

#### Scenario: Lock of an active session
- **WHEN** `lock_for_refresh` is called for an `ACTIVE` session
- **THEN** it returns that session

#### Scenario: Lock of a non-active session
- **WHEN** `lock_for_refresh` is called for a `PENDING` or `INVALIDATED` session
- **THEN** it returns `None`

### Requirement: Invalidation and deletion of sessions
`SessionService.invalidate` SHALL mark a session `INVALIDATED` so it stops authenticating. `close_user_sessions` SHALL delete every session of a subject in an application and return the number deleted, and `delete_expired` SHALL delete the invalidated sessions and those whose idle or absolute expiration is before now and return the number deleted. The service and repositories MUST flush but never commit.

#### Scenario: Invalidate
- **WHEN** `invalidate` is called on an active session
- **THEN** its status is `INVALIDATED` and its cookie no longer authenticates

#### Scenario: Close user sessions
- **WHEN** `close_user_sessions` is called for a subject with two sessions in the application, and another subject and another application also have sessions
- **THEN** it returns 2, those two cookies no longer authenticate and the other sessions remain

#### Scenario: Delete expired
- **WHEN** `delete_expired` runs with sessions that are idle-expired, absolute-expired or invalidated, an abandoned pending login, and valid active and pending ones
- **THEN** it returns the number of the first four kinds and only the valid sessions remain

### Requirement: Session options
`SessionOptions` SHALL provide defaults (idle 30 min, absolute 8 h, login 10 min, refresh window 5 min, activity interval 60 s, 30 pending logins, cookie `__Host-session`, secure, `lax`) and MUST raise `ConfigurationError`: an `activity_interval` above half of `idle_timeout`, a limit below 1, or a `__Host-`/`__Secure-` cookie name without `cookie_secure`. `from_configuration` SHALL read `oauth:session:*`, keeping the defaults.

#### Scenario: Invalid durations
- **WHEN** `SessionOptions` is built with `idle_timeout` longer than `absolute_timeout`, or any duration that is zero or negative
- **THEN** `ConfigurationError` is raised

#### Scenario: Activity interval too long
- **WHEN** `activity_interval` is longer than half of `idle_timeout`, such as the default 60 s with an idle timeout of 30 s
- **THEN** `ConfigurationError` is raised, and an interval of exactly half is accepted

#### Scenario: Partial configuration
- **WHEN** `from_configuration` finds `oauth:session:idleTimeoutSeconds`, `cookieName`, `cookieSecure` and `cookieSameSite` (for example `Strict`)
- **THEN** those values are set (the SameSite lower-cased) and every other option has its default

#### Scenario: Invalid configured value
- **WHEN** `from_configuration` reads a non-positive duration such as `0`
- **THEN** `ConfigurationError` is raised

#### Scenario: Invalid cookie settings
- **WHEN** the cookie name is empty or the SameSite is not `lax` or `strict`
- **THEN** `ConfigurationError` is raised

#### Scenario: Prefixed cookie name without secure
- **WHEN** the cookie name starts with `__Host-` or `__Secure-` and `cookie_secure` is false, directly or through `from_configuration`
- **THEN** `ConfigurationError` is raised naming the option and not the value, while an unprefixed name with `cookie_secure` false is accepted

#### Scenario: Limit of pending logins
- **WHEN** `SessionOptions` is built without the limit, with a limit below 1, or `from_configuration` reads `maxPendingLoginsPerAddress`
- **THEN** the default is 30, `ConfigurationError` is raised for a limit below 1, and the configured value is used

### Requirement: Periodic session cleanup
`SessionCleanup`, used as an async context manager, SHALL run a pass on entering and then one every `SessionCleanupOptions.interval` until it exits, each deleting expired and invalidated sessions. A failing pass MUST be logged by error type without stopping the process, and `run_once` SHALL return the number deleted and let errors propagate.

#### Scenario: Pass on start
- **WHEN** the context is entered with expired sessions, invalidated sessions or abandoned logins present
- **THEN** they are deleted before the block runs and valid sessions remain

#### Scenario: Periodic passes
- **WHEN** the context stays open for several intervals
- **THEN** a pass runs every interval and deletes the sessions that expired meanwhile

#### Scenario: Failing pass
- **WHEN** a pass raises an exception, including the one on entering
- **THEN** the exception is not propagated, only its type (not its message) is logged, and the next pass after the interval deletes the sessions

#### Scenario: Run once
- **WHEN** `run_once` is called
- **THEN** it returns the number deleted, and an error of the service propagates

#### Scenario: Double start
- **WHEN** `__aenter__` is called on an already started instance
- **THEN** `ConflictError` is raised and the first task keeps running

#### Scenario: Cleanup interval option
- **WHEN** `SessionCleanupOptions` is built or read from configuration with an interval of zero or less
- **THEN** `ConfigurationError` is raised

#### Scenario: Cleanup interval default
- **WHEN** `from_configuration` finds `oauth:cleanup:intervalSeconds`, or does not find it
- **THEN** the interval is that number of seconds, or 300 seconds respectively

#### Scenario: Stop
- **WHEN** the context exits, or exits without having started
- **THEN** no task remains, no more passes run and no error is raised

### Requirement: Session middleware protects requests
`OAuthSessionMiddleware` SHALL answer `401` with `{"errorCode": "UNAUTHENTICATED"}` and `Cache-Control: no-store` to every HTTP request outside the exempt paths that lacks a cookie of an authenticated session of an enabled application. An authenticated request SHALL reach the app with a `UserSession` that carries `access_token_expires_at`, which `UserSession.of(request)` returns or else raises `AuthenticationError`.

#### Scenario: Missing cookie
- **WHEN** a request to a protected path has no session cookie
- **THEN** the answer is `401` `UNAUTHENTICATED` with `no-store`, no cookie is set and the app is not reached

#### Scenario: Unknown, expired or invalidated cookie
- **WHEN** the cookie is unknown, or its session is expired or invalidated
- **THEN** the answer is `401` `UNAUTHENTICATED` and the cookie is deleted

#### Scenario: Disabled application
- **WHEN** the session belongs to an application that is not enabled
- **THEN** the answer is `401` `UNAUTHENTICATED` and the cookie is deleted

#### Scenario: Authenticated request
- **WHEN** the cookie authenticates
- **THEN** the app receives a `UserSession` with the session id, application id, subject, name, email and access token, and its `repr` omits the access token

#### Scenario: Expired access token that cannot be refreshed
- **WHEN** a session has no refresh token, or its refresh failed, and its access token has expired
- **THEN** the request is authenticated and `UserSession.access_token_expires_at` is the stored expiration, in the past, so the application can detect it; after a refresh it is the new expiration

#### Scenario: Unexpected failure
- **WHEN** authentication raises an unexpected error such as a database failure
- **THEN** the answer is `500` with `INTERNAL_ERROR`, the cookie is not deleted, the app is not reached and the error message is not logged or returned

#### Scenario: WebSocket
- **WHEN** a WebSocket connects outside the exempt paths
- **THEN** it is closed with code 1008, while exempt WebSocket paths and non-HTTP scopes such as lifespan pass through

#### Scenario: Activity
- **WHEN** authenticated requests arrive within and then after `activity_interval`
- **THEN** the idle expiration is unchanged for the first and extended for the second

#### Scenario: No session in an exempt route
- **WHEN** `UserSession.of` is called on a request without a `UserSession`, such as an exempt route
- **THEN** `AuthenticationError` is raised

### Requirement: Middleware exempt paths
The middleware SHALL let through without a session the `OAuthSessionMiddlewareOptions.exempt_paths` and everything below them (default `/api/v1/oauth`), and CORS preflight `OPTIONS` requests that carry `Access-Control-Request-Method`. `OAuthSessionMiddlewareOptions` MUST raise `ConfigurationError` for a path not starting with `/` or ending with `/`, and `from_configuration` SHALL read the comma-separated key `oauth:middleware:exemptPaths`.

#### Scenario: Exempt prefix
- **WHEN** a request targets `/api/v1/oauth/login` with the default options, or `/health/live` with `/health` exempt
- **THEN** it reaches the application without a session

#### Scenario: Similar prefix is not exempt
- **WHEN** a request targets `/healthy` with `/health` exempt
- **THEN** a session is required

#### Scenario: CORS preflight
- **WHEN** an `OPTIONS` request to a protected path carries `Access-Control-Request-Method`, and another does not
- **THEN** the first is not stopped by the middleware and the second answers `401`

#### Scenario: Invalid path
- **WHEN** options are built with `""`, `health`, `/health/` or `/`
- **THEN** `ConfigurationError` is raised

#### Scenario: Paths from configuration
- **WHEN** `from_configuration` reads `/health, /docs,`, or finds no key
- **THEN** the paths are `/health` and `/docs` (trimmed, empty items dropped), or the default, respectively, and an invalid configured path raises `ConfigurationError`

### Requirement: Transparent token refresh in the middleware
When the access token expires within the refresh window and a refresh token exists, the middleware SHALL call the client `refresh` while holding the row lock, store the new tokens and give the request the new access token. A provider `AuthenticationError` SHALL invalidate the session and answer `401`; other failures SHALL let the request continue with the current token.

#### Scenario: Successful refresh
- **WHEN** the access token expires within the window
- **THEN** `refresh` is called once with the refresh token, the stored tokens are replaced, `last_refreshed_at` is set, and this and later requests carry the new access token

#### Scenario: No refresh needed
- **WHEN** the access token is outside the window, or the session has no refresh token
- **THEN** `refresh` is not called and the request carries the current access token

#### Scenario: Provider rejects the refresh token
- **WHEN** `refresh` raises `AuthenticationError`
- **THEN** the session is `INVALIDATED`, the answer is `401` `UNAUTHENTICATED`, the cookie is deleted and the app is not reached

#### Scenario: Provider unavailable or failing
- **WHEN** `refresh` raises `IdentityProviderError` or any other exception
- **THEN** the request continues with the current access token, the session stays `ACTIVE` and a later request refreshes again

#### Scenario: Lock taken
- **WHEN** another request holds the lock of the session
- **THEN** the request continues with the current token and `refresh` is not called

#### Scenario: Refreshed meanwhile
- **WHEN** another request refreshed the tokens between the check and the lock
- **THEN** `refresh` is not called again

### Requirement: Session security events are logged
`SessionService` SHALL log at INFO the activation of a session (session id and subject) and the closing of the sessions of a user (application id, subject and count), and the middleware SHALL log at WARNING a request rejected for an invalid, expired or invalidated cookie, a session of a disabled application and a refresh token rejected by the provider, and trace each authentication at DEBUG. No record MAY contain cookies, tokens or secrets.

#### Scenario: Activation at INFO
- **WHEN** a login completes
- **THEN** an INFO record "Session activated" carries the session id and subject and no cookie or token

#### Scenario: Rejected session at WARNING
- **WHEN** a request carries an unknown cookie, or the session belongs to a disabled application, or its refresh token is rejected
- **THEN** a WARNING is logged without the cookie value

### Requirement: Pending login count by address
`SessionsRepository.count_pending_by_address(ip_address, now)` SHALL return the number of `PENDING` sessions of that IP whose idle and absolute expirations are after `now`.

#### Scenario: Only live pending logins of the address count
- **WHEN** an address has pending sessions, an expired pending one, an active one, and another address has a pending one
- **THEN** the count of the address includes only its unexpired pending sessions

### Requirement: Session and option traces
The session repositories and `SessionService` lookups SHALL trace their flow at DEBUG with identifiers only, `SessionsRepository.lock_for_refresh` SHALL log a WARNING when it returns `None`, and each OAuth options `from_configuration` SHALL log a WARNING naming each key whose default is used. No record MAY contain tokens, cookies, hashes or values.

#### Scenario: Lock not taken
- **WHEN** `lock_for_refresh` finds no active unlocked session
- **THEN** a WARNING with the session id is logged and `None` is returned

#### Scenario: Lookup branches
- **WHEN** `authenticate` receives an unknown cookie
- **THEN** a DEBUG record says the cookie is unknown and no record contains the cookie value

#### Scenario: Default in use
- **WHEN** `SessionOptions.from_configuration` finds no `oauth:session:idleTimeoutSeconds`
- **THEN** a WARNING `Using the default: key=oauth:session:idleTimeoutSeconds` is logged

### Requirement: OAuth table comments
The system SHALL declare a comment on the tables `applications`, `application_domains` and `sessions` and on every column, including foreign keys. The comment of each personal-data column of `sessions` (`ip_address`, `subject`, `user_name`, `user_email`) MUST state that it holds personal data.

#### Scenario: Table and column comments
- **WHEN** the metadata of the OAuth models is inspected
- **THEN** each table and each column has a non-empty comment

#### Scenario: Personal data marked
- **WHEN** the comment of `sessions.user_email` is read
- **THEN** it states that the column holds personal data
