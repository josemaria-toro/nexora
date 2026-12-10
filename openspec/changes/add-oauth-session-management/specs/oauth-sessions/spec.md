## ADDED Requirements
### Requirement: Session and application persistence
The system SHALL persist applications (`ApplicationModel`), their allowed origins (`ApplicationDomainModel`) and sessions (`SessionModel`, status `PENDING`, `ACTIVE` or `INVALIDATED`). The database MUST reject a pending session without login data and an active one without user data.

#### Scenario: Active session without user data is rejected
- **WHEN** an `ACTIVE` session is stored without a token hash, subject, access token, access token expiration or last activity
- **THEN** the database rejects the row

#### Scenario: Origin lookup is exact
- **WHEN** `exists` is called with an origin registered for another application or with a different port
- **THEN** it returns false

#### Scenario: Unknown client id
- **WHEN** `find_by_client_id` is called with an unknown identifier
- **THEN** it returns `None`

#### Scenario: Repository lookups
- **WHEN** `ApplicationsRepository.find_by_client_id` and `ApplicationDomainsRepository.exists` are used
- **THEN** the first returns the application or `None`, and the second is true only for an exact origin registered for that application

### Requirement: Login start without storing secrets
`SessionService.start_login` SHALL create a `PENDING` session for an application, redirect URL and client IP, expiring after `login_timeout`, and return a `LoginStart` with the random state, nonce and PKCE code verifier. The database MUST keep only the SHA-256 of the state and nonce and the encrypted verifier, and these values SHALL be excluded from the `repr` of `LoginStart`.

#### Scenario: Pending session created
- **WHEN** `start_login` is called
- **THEN** a `PENDING` session exists whose `state_hash` equals the SHA-256 of the returned state and whose verifier is stored encrypted, and `code_verifier(session)` returns the returned verifier

#### Scenario: Pending lookup and expiry
- **WHEN** `find_pending` is called with the state after the login duration has passed, or after the session is no longer `PENDING`
- **THEN** it returns `None`

#### Scenario: Nonce comparison
- **WHEN** `nonce_matches` is called with the original nonce, and then with a different one
- **THEN** it returns true for the first and false for the second

### Requirement: Session activation and authentication by cookie
`SessionService.activate` SHALL turn a pending session into an `ACTIVE` one, clear its login data and return a new opaque cookie value of which only the SHA-256 is stored. `authenticate` SHALL return the session only when it is `ACTIVE` and not expired, otherwise `None`. `touch` SHALL extend the idle expiration, at most once per `activity_interval`.

#### Scenario: Activation
- **WHEN** a pending session is activated
- **THEN** its status is `ACTIVE`, its state hash, nonce hash and verifier are cleared, the idle expiration is the earlier of `idle_timeout` and the absolute expiration, and the returned cookie authenticates it

#### Scenario: Unknown, expired or invalidated cookie
- **WHEN** `authenticate` receives an unknown cookie value, or the session is idle-expired, absolute-expired or `INVALIDATED`
- **THEN** it returns `None`

#### Scenario: Tokens are decrypted on demand
- **WHEN** `access_token` and `refresh_token` are called on an activated session
- **THEN** they return the original values, and `refresh_token` returns `None` if none was stored

#### Scenario: Touch after the interval
- **WHEN** `touch` is called after `activity_interval` since the last activity
- **THEN** `last_activity_at` is updated and the idle expiration is extended up to the absolute expiration at most

#### Scenario: Touch within the interval
- **WHEN** `touch` is called before `activity_interval` has passed
- **THEN** the session is not modified


### Requirement: Token refresh primitives
`SessionService.needs_refresh` SHALL be true when the access token expires within `refresh_window` and false when it has no expiration. `lock_for_refresh` SHALL return the active session locked for the transaction, or `None` when it is missing, not active or locked by another transaction. `store_tokens` SHALL replace the access token and its expiration and record `last_refreshed_at`, keeping the previous refresh token when none is given.

#### Scenario: Refresh needed
- **WHEN** the access token expires in less than `refresh_window`
- **THEN** `needs_refresh` returns true

#### Scenario: Refresh token kept
- **WHEN** `store_tokens` is called with `refresh_token=None`
- **THEN** the stored refresh token is unchanged and the access token is replaced

#### Scenario: Lock of a non-active session
- **WHEN** `lock_for_refresh` is called for an `INVALIDATED` session
- **THEN** it returns `None`

### Requirement: Invalidation and deletion of sessions
`SessionService.invalidate` SHALL mark a session `INVALIDATED` so it stops authenticating. `close_user_sessions` SHALL delete every session of a subject in an application and return the number deleted, and `delete_expired` SHALL delete the invalidated sessions and those whose idle or absolute expiration is before now and return the number deleted. The service and repositories MUST flush but never commit.

#### Scenario: Close user sessions
- **WHEN** `close_user_sessions` is called for a subject with two sessions in the application and one in another application
- **THEN** it returns 2 and the session of the other application remains

#### Scenario: Delete expired
- **WHEN** `delete_expired` runs with one expired, one invalidated and one valid session
- **THEN** it returns 2 and the valid session remains

### Requirement: Session options
`SessionOptions` SHALL provide defaults (idle 30 minutes, absolute 8 hours, login 10 minutes, refresh window 5 minutes, activity interval 60 seconds, cookie `__Host-session`, secure, `lax`) and MUST raise `ConfigurationError` for invalid values. `from_configuration` SHALL read the keys `oauth:session:*`, keeping the default of missing keys.

#### Scenario: Invalid durations
- **WHEN** `SessionOptions` is built with `idle_timeout` longer than `absolute_timeout`
- **THEN** `ConfigurationError` is raised

#### Scenario: Partial configuration
- **WHEN** `from_configuration` finds only `oauth:session:idleTimeoutSeconds`
- **THEN** that duration is set and every other option has its default

#### Scenario: Invalid cookie settings
- **WHEN** the cookie name is empty, the SameSite is not `lax` or `strict`, or a duration is not positive
- **THEN** `ConfigurationError` is raised

### Requirement: Periodic session cleanup
`SessionCleanup`, used as an async context manager, SHALL run a pass on entering and then one every `SessionCleanupOptions.interval` until it exits, each deleting expired and invalidated sessions. A failing pass MUST be logged by error type without stopping the process, and `run_once` SHALL return the number deleted and let errors propagate.

#### Scenario: Pass on start
- **WHEN** the context is entered with expired sessions present
- **THEN** they are deleted before the block runs

#### Scenario: Failing pass
- **WHEN** a pass raises an exception
- **THEN** the exception is not propagated and the next pass runs after the interval

#### Scenario: Double start
- **WHEN** `__aenter__` is called on an already started instance
- **THEN** `ConflictError` is raised

#### Scenario: Options
- **WHEN** `SessionCleanupOptions` is built with a non-positive interval, or read from configuration
- **THEN** `ConfigurationError` is raised for the first, and the second reads `oauth:cleanup:intervalSeconds` with a default of 300 seconds

#### Scenario: Stop
- **WHEN** the context exits
- **THEN** no task remains and no more passes run

### Requirement: Session middleware protects requests
`OAuthSessionMiddleware` SHALL answer `401` with `{"errorCode": "UNAUTHENTICATED"}` and `Cache-Control: no-store` to every HTTP request outside the exempt paths that lacks a cookie of an authenticated session of an enabled application. An authenticated request SHALL reach the app with a `UserSession`, which `UserSession.of(request)` returns or else raises `AuthenticationError`.

#### Scenario: Missing cookie
- **WHEN** a request to a protected path has no session cookie
- **THEN** the answer is `401` `UNAUTHENTICATED` and no cookie is deleted

#### Scenario: Disabled application
- **WHEN** the session belongs to an application that is not enabled
- **THEN** the answer is `401` and the cookie is deleted

#### Scenario: Authenticated request
- **WHEN** the cookie authenticates
- **THEN** the app receives a `UserSession` with the session id, application id, subject, name, email and access token

#### Scenario: Unexpected failure
- **WHEN** authentication raises an unexpected error
- **THEN** the answer is `500` with `INTERNAL_ERROR` and the cookie is not deleted

#### Scenario: WebSocket
- **WHEN** a WebSocket connects outside the exempt paths
- **THEN** it is closed with code 1008

#### Scenario: Activity
- **WHEN** an authenticated request arrives after `activity_interval`
- **THEN** the session is extended

### Requirement: Middleware exempt paths
The middleware SHALL let through without a session the paths in `OAuthSessionMiddlewareOptions.exempt_paths` and everything below them (default `/api/v1/oauth`), and CORS preflight `OPTIONS` requests that carry `Access-Control-Request-Method`. `OAuthSessionMiddlewareOptions` MUST raise `ConfigurationError` for a path that does not start with `/` or ends with `/`, and `from_configuration` SHALL read the comma-separated key `oauth:middleware:exemptPaths`.

#### Scenario: Exempt prefix
- **WHEN** a request targets `/api/v1/oauth/login` with the default options
- **THEN** it reaches the application without a session

#### Scenario: Similar prefix is not exempt
- **WHEN** a request targets `/api/v1/oauthx`
- **THEN** a session is required

#### Scenario: Invalid path
- **WHEN** options are built with `/api/`
- **THEN** `ConfigurationError` is raised

### Requirement: Transparent token refresh in the middleware
When the access token expires within the refresh window and a refresh token exists, the middleware SHALL call the client `refresh` while holding the row lock, store the new tokens and give the request the new access token. A provider `AuthenticationError` SHALL invalidate the session and answer `401`; other failures SHALL let the request continue with the current token.

#### Scenario: Successful refresh
- **WHEN** the access token expires within the window
- **THEN** the stored tokens are replaced and the `UserSession` carries the new access token

#### Scenario: Provider rejects the refresh token
- **WHEN** `refresh` raises `AuthenticationError`
- **THEN** the session is `INVALIDATED`, the answer is `401` and the cookie is deleted

#### Scenario: Provider unavailable
- **WHEN** `refresh` raises `IdentityProviderError`
- **THEN** the request continues with the current access token

#### Scenario: Lock taken
- **WHEN** another request holds the lock of the session
- **THEN** the request continues with the current token and `refresh` is not called
