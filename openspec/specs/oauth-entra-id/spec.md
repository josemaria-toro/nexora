# oauth-entra-id Specification

## Purpose

Provide login through Microsoft Entra ID with the authorization code flow and PKCE: an identity provider client that validates identity tokens and refreshes them, and a router with the login, callback and logout endpoints.

## Requirements

### Requirement: Entra ID options
`EntraIdOptions` SHALL require a `redirect_uri` that uses `https` (`http` only for `localhost`), an `authority` that uses `https` (default `https://login.microsoftonline.com`), and positive `request_timeout` (10 s), `clock_skew` (60 s) and `keys_cache_ttl` (1 h), and MUST raise `ConfigurationError` otherwise. `from_configuration` SHALL read `oauth:entra:redirectUri` (required), `authority` and the `...Seconds` keys, defaulting the other keys.

#### Scenario: Insecure redirect URI
- **WHEN** `EntraIdOptions` is built with `http://example.com/callback`
- **THEN** `ConfigurationError` is raised

#### Scenario: Defaults and local HTTP
- **WHEN** `EntraIdOptions` is built with only `http://localhost:8000/callback`
- **THEN** it is accepted with the default authority and the default durations

#### Scenario: Invalid authority or duration
- **WHEN** the authority is empty or not `https`, or a duration is zero
- **THEN** `ConfigurationError` is raised

#### Scenario: Configuration read
- **WHEN** `from_configuration` finds `redirectUri`, `authority` and `requestTimeoutSeconds` but no `clockSkewSeconds`
- **THEN** the options carry those values and the default clock skew, and a value that fails validation raises `ConfigurationError`

#### Scenario: Missing redirect URI in configuration
- **WHEN** `from_configuration` finds no `oauth:entra:redirectUri`
- **THEN** `ConfigurationError` is raised

### Requirement: Authorization URL with PKCE
`EntraIdClient.authorization_url` SHALL return `{authority}/{tenant}/oauth2/v2.0/authorize` with the query `client_id`, `response_type=code`, `redirect_uri`, `response_mode=query`, `scope`, `state`, `nonce`, `code_challenge` (base64url SHA-256 of the verifier, no padding) and `code_challenge_method=S256`. The scope SHALL always include `openid`, and it MUST raise `ArgumentError` when the tenant of the application is not a GUID.

#### Scenario: URL built
- **WHEN** it is called for an application with scopes `profile offline_access`
- **THEN** the scope is `openid profile offline_access` and the code challenge matches the verifier

#### Scenario: Invalid tenant
- **WHEN** the application tenant is `../evil`
- **THEN** `ArgumentError` is raised, also by `exchange_code` and `refresh`, and no HTTP request is made

#### Scenario: Openid always requested
- **WHEN** the application scopes are only `profile`
- **THEN** the scope is `openid profile`

### Requirement: Code exchange and identity token validation
`EntraIdClient.exchange_code` SHALL post the code, verifier and client secret to the tenant token endpoint without following redirects, validate the identity token and return a `LoginResult` with tokens, user (subject from `oid` or else `sub`) and nonce. It MUST raise `AuthenticationError` for a provider `400` or `401` or an invalid token, and `IdentityProviderError` when the provider fails or answers unexpectedly.

#### Scenario: Valid exchange
- **WHEN** the provider returns valid tokens and an identity token signed with a tenant key
- **THEN** a `LoginResult` with the user and tokens is returned

#### Scenario: Rejected code
- **WHEN** the provider answers `400`
- **THEN** `AuthenticationError` is raised

#### Scenario: Provider unavailable
- **WHEN** the HTTP call fails or the provider answers a status other than success, `400` or `401` (such as `302`, `429` or `500`)
- **THEN** `IdentityProviderError` is raised with a fixed message that contains no token, code, secret or provider text

#### Scenario: Wrong algorithm or audience
- **WHEN** the identity token uses `HS256` or `none`, or has another audience
- **THEN** `AuthenticationError` is raised

#### Scenario: Subject and email fallbacks
- **WHEN** the identity token has no `oid` and no `email` but has a `preferred_username`
- **THEN** the subject is `sub` and the email is empty, because `preferred_username` is never used as an email, with a missing refresh token left empty

#### Scenario: Invalid token claims
- **WHEN** the identity token has a wrong issuer, an expired time beyond `clock_skew`, no `iat`, no `tid` or another one, no `kid`, a bad signature, is malformed or has no `oid` and no `sub`
- **THEN** `AuthenticationError` is raised

#### Scenario: Unexpected provider response
- **WHEN** the body is not a JSON object, has no identity token, no access token, or an `expires_in` that is missing, not a number or not positive
- **THEN** `IdentityProviderError` is raised

#### Scenario: Token lifetime out of range
- **WHEN** `expires_in` is above 24 hours, a huge integer such as `1e300` or infinite, in a code exchange or a refresh
- **THEN** `IdentityProviderError` is raised with the fixed message, not an unexpected error

### Requirement: Signing key cache
`EntraIdClient` SHALL fetch the tenant signing keys from `{authority}/{tenant}/discovery/v2.0/keys`, cache them for `keys_cache_ttl` with a single `BaseCache.set`, and refetch them when a token names an unknown `kid` at most once per `MIN_REFETCH_INTERVAL` (30 seconds) per tenant. An unknown key after that SHALL raise `AuthenticationError`, and a key fetch that fails or returns an unexpected body SHALL raise `IdentityProviderError`. A cache failure MUST NOT fail the validation.

#### Scenario: Keys cached
- **WHEN** two identity tokens signed with the same known key are validated
- **THEN** the keys are fetched once

#### Scenario: Key rotation
- **WHEN** a token names a `kid` not in the cache and the minimum interval has elapsed
- **THEN** the keys are fetched again and the token is validated with the new key

#### Scenario: Unknown key after a fetch
- **WHEN** a token names a `kid` that is not in the keys just fetched
- **THEN** `AuthenticationError` is raised after that single fetch

#### Scenario: Key fetch fails
- **WHEN** the keys endpoint is unreachable, answers `500` or returns a body without a list of keys
- **THEN** `IdentityProviderError` is raised

#### Scenario: Unusable key
- **WHEN** the key of the token cannot be loaded as a signing key
- **THEN** `AuthenticationError` is raised

#### Scenario: Refetch throttled
- **WHEN** unknown `kid` tokens arrive repeatedly within the minimum interval
- **THEN** no new fetch is made and `AuthenticationError` is raised

#### Scenario: Cache write fails
- **WHEN** caching the fetched keys with `set` raises `OverflowError`
- **THEN** the token is validated with the keys just fetched, no error is raised and the previously cached keys are not removed

#### Scenario: Cached element of another type
- **WHEN** the cached keys are not a list
- **THEN** they are treated as a miss and the keys are fetched

### Requirement: Token refresh with the provider
`EntraIdClient.refresh` SHALL post the `refresh_token` grant and return `IdentityTokens` with the new access token and lifetime; the refresh token SHALL be the new one when the provider issues it and otherwise the one given. A `400` or `401` MUST raise `AuthenticationError` and other failures `IdentityProviderError`.

#### Scenario: Rotated refresh token
- **WHEN** the provider returns a new refresh token
- **THEN** the result carries the new one

#### Scenario: Refresh token not returned
- **WHEN** the provider returns no refresh token
- **THEN** the result carries the refresh token that was given

#### Scenario: Refresh rejected
- **WHEN** the provider answers `400` or `401`
- **THEN** `AuthenticationError` is raised

#### Scenario: Refresh provider failure
- **WHEN** the provider answers `503`
- **THEN** `IdentityProviderError` is raised

### Requirement: Router options
`OAuthRouterOptions` SHALL define the route `prefix` (default `/api/v1/oauth`, which MUST start with `/` and not end with it, otherwise `ConfigurationError`) and `behind_proxy` (default false). `from_configuration` SHALL read `oauth:router:prefix` and `oauth:router:behindProxy`, keeping defaults for missing keys. With `behind_proxy` the client address SHALL be the last entry of `X-Forwarded-For`, else the address of the connection (or `unknown`).

#### Scenario: Invalid prefix
- **WHEN** the prefix is `api/`
- **THEN** `ConfigurationError` is raised

#### Scenario: Defaults and configuration
- **WHEN** `from_configuration` finds `oauth:router:prefix` `/auth` and `behindProxy` `true`, or no keys
- **THEN** the options are `/auth` with `behind_proxy` true, or the defaults, and a configured prefix `auth` raises `ConfigurationError`

#### Scenario: Forwarded address trusted only behind a proxy
- **WHEN** a login arrives with `X-Forwarded-For: 1.1.1.1, 2.2.2.2`
- **THEN** the session records `2.2.2.2` with `behind_proxy` true and the connection address otherwise, or `unknown` when the connection has none; an empty header falls back to the connection address

### Requirement: Login endpoint
`GET {prefix}/login?clientId=&redirectUrl=` SHALL create a pending session, set the browser binding cookie (`HttpOnly`, `SameSite=Lax`, scoped to `{prefix}/callback`, valid for `login_timeout`) and redirect (`302`) to the provider. It SHALL answer `400` for a bad client or a URL not allowed, `429` `TOO_MANY_LOGINS` with `Retry-After` when the address exceeds its pending logins, and `500` `INTERNAL_ERROR` on an unexpected failure.

#### Scenario: Successful login start
- **WHEN** a registered client and an allowed redirect URL are sent
- **THEN** the answer is a `302` to the authorization URL and a `PENDING` session exists

#### Scenario: Binding cookie
- **WHEN** a login starts
- **THEN** the answer sets the binding cookie with `HttpOnly`, `Secure` as `SessionOptions`, `SameSite=Lax`, path `{prefix}/callback`, `Max-Age` equal to `login_timeout` and no `Domain`, and only the hash of its value is stored

#### Scenario: Unregistered origin
- **WHEN** the redirect URL origin is not registered for the application
- **THEN** the answer is `400` `INVALID_REDIRECT_URL` and no session is created

#### Scenario: Unknown client
- **WHEN** the client id is missing, unknown or disabled
- **THEN** the answer is `400` `INVALID_CLIENT`

#### Scenario: Return URL rules
- **WHEN** the return URL is not `https` (or `http` on `localhost`), has credentials or an invalid port
- **THEN** the answer is `400` `INVALID_REDIRECT_URL`

#### Scenario: Fragment dropped
- **WHEN** the return URL has a fragment and a registered origin
- **THEN** the pending session stores the URL without the fragment; the origin comparison ignores host case and the default port and accepts `localhost` over `http` and IPv6 hosts

#### Scenario: Unexpected failure
- **WHEN** the database fails or `authorization_url` raises during login
- **THEN** the answer is `500` `INTERNAL_ERROR` without the cause, and no session is kept

#### Scenario: Too many pending logins
- **WHEN** the client address already has `max_pending_logins_per_address` unexpired pending logins
- **THEN** the answer is `429` `TOO_MANY_LOGINS` with `Retry-After` equal to `login_timeout` in seconds, `no-store`, no binding cookie, no session is created and a WARNING without secrets is logged

### Requirement: Callback success
`GET {prefix}/callback` SHALL, for the `state` of a pending session, its binding cookie and a `code`, exchange the code, check the nonce, activate the session and redirect (`302`) to the stored return URL with `success=true`, setting the session cookie. A missing, unknown, expired or used `state`, or a missing or different binding, SHALL answer `400` `INVALID_STATE` before the code is exchanged, and every answer SHALL delete the binding cookie.

#### Scenario: Successful callback
- **WHEN** the provider accepts the code and the nonce matches
- **THEN** the answer redirects to the stored return URL, keeping its query and adding `success=true`, the cookie is set and the session is `ACTIVE`; no database transaction is open during the code exchange

#### Scenario: Unknown state
- **WHEN** the state is missing, empty, unknown or of an expired login
- **THEN** the answer is `400` `INVALID_STATE` and the provider is not called

#### Scenario: Binding missing or different
- **WHEN** the callback has a valid state but no binding cookie, or the cookie of another login
- **THEN** the answer is `400` `INVALID_STATE`, a warning is logged without secrets, the provider is not called and the login stays pending

#### Scenario: Binding cookie deleted
- **WHEN** the callback answers
- **THEN** the answer deletes the binding cookie for the callback path

#### Scenario: State cannot be reused
- **WHEN** the same successful callback is repeated
- **THEN** the answer is `400` `INVALID_STATE`

#### Scenario: Failure before the login is found
- **WHEN** the database fails while the callback looks for the login
- **THEN** the answer is `500` `INTERNAL_ERROR` without the cause

#### Scenario: Cookie attributes
- **WHEN** the callback succeeds
- **THEN** the cookie is `HttpOnly`, path `/`, without `Domain`, with name, `Secure` and `SameSite` from `SessionOptions` and `Max-Age` equal to the absolute timeout

### Requirement: Callback failures
When a pending session is found but the login cannot complete, the callback SHALL invalidate it and redirect (`302`) to the application `error_url` with `success=false` and an `errorCode`, setting no cookie. The `errorCode` is `INVALID_CLIENT` for a disabled application, `ACCESS_DENIED` when the provider sent `error`, `INVALID_TOKEN` for a missing or different nonce and otherwise `TOKEN_EXCHANGE_FAILED`, `IDP_UNAVAILABLE` or `INTERNAL_ERROR`. The trusted `error_url` is not origin-checked.

#### Scenario: User denies access
- **WHEN** the callback carries `error=access_denied` with a valid state (the `error_url` is assumed correct and its origin is not checked)
- **THEN** it redirects to the error URL with `errorCode=ACCESS_DENIED` and the session is invalidated

#### Scenario: Nonce mismatch
- **WHEN** the identity token nonce differs from the one of the login or is absent
- **THEN** it redirects with `errorCode=INVALID_TOKEN` and sets no cookie

#### Scenario: Provider down
- **WHEN** the client raises `IdentityProviderError`
- **THEN** it redirects with `errorCode=IDP_UNAVAILABLE` and the session is invalidated

#### Scenario: Exchange refused or missing code
- **WHEN** there is no `code` or the client raises `AuthenticationError`
- **THEN** it redirects with `errorCode=TOKEN_EXCHANGE_FAILED` and the session is invalidated, so the same `state` then answers `400` `INVALID_STATE`

#### Scenario: Other failure
- **WHEN** the client raises another exception
- **THEN** it redirects with `errorCode=INTERNAL_ERROR`

#### Scenario: Invalidation fails
- **WHEN** the invalidation of the login fails while a failure is handled
- **THEN** the redirect to the error URL is still sent and the cause is not logged

#### Scenario: Login disappears during exchange
- **WHEN** the pending session is no longer found after the code exchange
- **THEN** it redirects with `errorCode=TOKEN_EXCHANGE_FAILED`

#### Scenario: Application disabled during the login
- **WHEN** the application is disabled after the login started and the callback arrives with a valid state
- **THEN** the login is invalidated, the answer redirects to the error URL with `errorCode=INVALID_CLIENT`, no cookie is set and the provider is not called

### Requirement: Logout and response hygiene
`POST {prefix}/logout` SHALL delete every session of the user of the cookie in that application when the cookie authenticates, answer `204` and delete the cookie, also when the cookie is missing or invalid; an unexpected failure SHALL answer `500` with `INTERNAL_ERROR`. Every answer of the router MUST carry `Cache-Control: no-store`, and no answer or log record MAY contain tokens, codes, states, nonces, cookie values or secrets.

#### Scenario: Logout with a session
- **WHEN** a valid cookie is sent to logout
- **THEN** the answer is `204`, the cookie is deleted and all sessions of that user in the application are removed

#### Scenario: Logout without a session
- **WHEN** no cookie is sent
- **THEN** the answer is `204` and the cookie is deleted

#### Scenario: Invalid or expired session
- **WHEN** the cookie is unknown or its session has expired
- **THEN** the answer is `204`, the cookie is deleted and no session is removed

#### Scenario: Logout failure
- **WHEN** the database fails during logout
- **THEN** the answer is `500` `INTERNAL_ERROR` without the cause

#### Scenario: Method
- **WHEN** logout is requested with `GET`
- **THEN** the answer is `405`

#### Scenario: No secrets
- **WHEN** a full login, a repeated callback, a failed login and a logout have run
- **THEN** no body or log record contains tokens, state, nonce, code verifier or the cookie value

#### Scenario: No caching
- **WHEN** any route answers
- **THEN** the header `Cache-Control: no-store` is present

### Requirement: The email is informational
`EntraIdClient` SHALL take the email of the user only from the `email` claim of the identity token, never from `preferred_username`. The email is not verified by the provider: it is informational, and `UserSession.email` MUST NOT be used to link accounts or to authorize; the subject is the stable identifier.

#### Scenario: Only the email claim
- **WHEN** the identity token has `email` and `preferred_username`, or only the second
- **THEN** the email is the `email` claim, or empty when there is none

### Requirement: Login security events are logged
The router SHALL log at WARNING each rejected login or callback (`INVALID_CLIENT`, `INVALID_REDIRECT_URL`, `INVALID_STATE`, `INVALID_TOKEN`, `ACCESS_DENIED`, `TOKEN_EXCHANGE_FAILED`, `IDP_UNAVAILABLE`) with the error code, the application id when known and the client address, and at INFO each logout with the session id, application id and subject. It MUST NOT log state, code, nonce, cookies, tokens or request values, and SHALL trace each handler entry at DEBUG.

#### Scenario: Rejections are warnings
- **WHEN** a login with an unknown client, a callback with an unknown state or a nonce mismatch is rejected
- **THEN** a WARNING with the error code and the client address is logged and it contains no state, nonce, client id or redirect URL

#### Scenario: Logout is traced
- **WHEN** a user logs out
- **THEN** an INFO record carries the session id, application id and subject and no cookie value
