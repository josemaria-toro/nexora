## ADDED Requirements
### Requirement: Entra ID options
`EntraIdOptions` SHALL require a `redirect_uri` that uses `https` (`http` only for `localhost`), an `authority` that uses `https` (default `https://login.microsoftonline.com`), and positive `request_timeout` (10 s), `clock_skew` (60 s) and `keys_cache_ttl` (1 h), and MUST raise `ConfigurationError` otherwise. `from_configuration` SHALL read `oauth:entra:redirectUri` (required), `authority` and the `...Seconds` keys, keeping the default of missing optional keys.

#### Scenario: Insecure redirect URI
- **WHEN** `EntraIdOptions` is built with `http://example.com/callback`
- **THEN** `ConfigurationError` is raised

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
- **THEN** `ArgumentError` is raised

### Requirement: Code exchange and identity token validation
`EntraIdClient.exchange_code` SHALL post the code, verifier and client secret to the tenant token endpoint without following redirects, validate the identity token and return a `LoginResult` with tokens, user (subject from `oid` or else `sub`) and nonce. It MUST raise `AuthenticationError` for a provider `400` or `401` or an invalid token, and `IdentityProviderError` when the provider fails or answers unexpectedly.

#### Scenario: Valid exchange
- **WHEN** the provider returns valid tokens and an identity token signed with a tenant key
- **THEN** a `LoginResult` with the user and tokens is returned

#### Scenario: Rejected code
- **WHEN** the provider answers `400`
- **THEN** `AuthenticationError` is raised

#### Scenario: Provider unavailable
- **WHEN** the HTTP call fails or the provider answers `500`
- **THEN** `IdentityProviderError` is raised with a fixed message that contains no token, code or secret

#### Scenario: Wrong algorithm or audience
- **WHEN** the identity token uses `HS256` or has another audience
- **THEN** `AuthenticationError` is raised

#### Scenario: Subject and email fallbacks
- **WHEN** the identity token has no `oid` and no `email`
- **THEN** the subject is `sub` and the email is `preferred_username`

#### Scenario: Invalid token claims
- **WHEN** the identity token has a wrong issuer, expired time, other `tid`, no `kid`, a bad signature or no subject
- **THEN** `AuthenticationError` is raised

#### Scenario: Unexpected provider response
- **WHEN** the body has no identity token, no access token or an invalid `expires_in`
- **THEN** `IdentityProviderError` is raised

### Requirement: Signing key cache
`EntraIdClient` SHALL fetch the tenant signing keys from `{authority}/{tenant}/discovery/v2.0/keys`, cache them for `keys_cache_ttl`, and refetch them when a token names an unknown `kid` at most once per `MIN_REFETCH_INTERVAL` (30 seconds) per tenant. An unknown key after that SHALL raise `AuthenticationError`, and a key fetch that fails or returns an unexpected body SHALL raise `IdentityProviderError`.

#### Scenario: Keys cached
- **WHEN** two identity tokens signed with the same known key are validated
- **THEN** the keys are fetched once

#### Scenario: Key rotation
- **WHEN** a token names a `kid` not in the cache and the minimum interval has elapsed
- **THEN** the keys are fetched again and the token is validated with the new key

#### Scenario: Refetch throttled
- **WHEN** unknown `kid` tokens arrive repeatedly within the minimum interval
- **THEN** no new fetch is made and `AuthenticationError` is raised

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

### Requirement: Router options
`OAuthRouterOptions` SHALL define the route `prefix` (default `/api/v1/oauth`, which MUST start with `/` and not end with it, otherwise `ConfigurationError`) and `behind_proxy` (default false). `from_configuration` SHALL read `oauth:router:prefix` and `oauth:router:behindProxy`, keeping defaults for missing keys. With `behind_proxy` the client address SHALL be the last entry of `X-Forwarded-For`, else the address of the connection (or `unknown`).

#### Scenario: Invalid prefix
- **WHEN** the prefix is `api/`
- **THEN** `ConfigurationError` is raised

#### Scenario: Forwarded address trusted only behind a proxy
- **WHEN** a login arrives with `X-Forwarded-For: 1.1.1.1, 2.2.2.2`
- **THEN** the session records `2.2.2.2` with `behind_proxy` true and the connection address otherwise

### Requirement: Login endpoint
`GET {prefix}/login?clientId=&redirectUrl=` SHALL create a pending session and redirect (`302`) to the provider authorization URL. It SHALL answer `400` `INVALID_CLIENT` for a missing, unknown or disabled client and `400` `INVALID_REDIRECT_URL` for a return URL that is not allowed, and `500` `INTERNAL_ERROR` on an unexpected failure.

#### Scenario: Successful login start
- **WHEN** a registered client and an allowed redirect URL are sent
- **THEN** the answer is a `302` to the authorization URL and a `PENDING` session exists

#### Scenario: Unregistered origin
- **WHEN** the redirect URL origin is not registered for the application
- **THEN** the answer is `400` `INVALID_REDIRECT_URL` and no session is created

#### Scenario: Unknown client
- **WHEN** the client id is unknown
- **THEN** the answer is `400` `INVALID_CLIENT`

#### Scenario: Return URL rules
- **WHEN** the return URL is not `https` (or `http` on `localhost`), has credentials or an invalid port
- **THEN** the answer is `400` `INVALID_REDIRECT_URL`

#### Scenario: Fragment dropped
- **WHEN** the return URL has a fragment and a registered origin
- **THEN** the pending session stores the URL without the fragment

#### Scenario: Unexpected failure
- **WHEN** the database fails during login
- **THEN** the answer is `500` `INTERNAL_ERROR` and no session is kept

### Requirement: Callback success
`GET {prefix}/callback` SHALL, for the `state` of a pending session and a `code`, exchange the code, check the nonce, activate the session and redirect (`302`) to the stored return URL with `success=true`, setting the session cookie. A missing, unknown, expired or used `state` SHALL answer `400` `INVALID_STATE`.

#### Scenario: Successful callback
- **WHEN** the provider accepts the code and the nonce matches
- **THEN** the answer redirects with `success=true`, the cookie is set and the session is `ACTIVE`

#### Scenario: Unknown state
- **WHEN** the state matches no pending session
- **THEN** the answer is `400` `INVALID_STATE`

#### Scenario: State cannot be reused
- **WHEN** the same successful callback is repeated
- **THEN** the answer is `400` `INVALID_STATE`

#### Scenario: Cookie attributes
- **WHEN** the callback succeeds
- **THEN** the cookie is `HttpOnly`, path `/`, with `Secure` and `SameSite` from `SessionOptions` and `Max-Age` equal to the absolute timeout

### Requirement: Callback failures
When a pending session is found but the login cannot complete, the callback SHALL invalidate it and redirect (`302`) to the application `error_url` with `success=false` and an `errorCode`, setting no cookie. The code is `ACCESS_DENIED` when the provider sent `error` and `INVALID_TOKEN` for a nonce mismatch.

#### Scenario: User denies access
- **WHEN** the callback carries `error=access_denied` with a valid state
- **THEN** it redirects to the error URL with `errorCode=ACCESS_DENIED` and the session is invalidated

#### Scenario: Nonce mismatch
- **WHEN** the identity token nonce differs from the one of the login
- **THEN** it redirects with `errorCode=INVALID_TOKEN` and sets no cookie

#### Scenario: Provider down
- **WHEN** the client raises `IdentityProviderError`
- **THEN** it redirects with `errorCode=IDP_UNAVAILABLE`

#### Scenario: Other error codes
- **WHEN** there is no `code` or the client raises `AuthenticationError`, or the client raises `IdentityProviderError`, or another failure occurs
- **THEN** the `errorCode` is `TOKEN_EXCHANGE_FAILED`, `IDP_UNAVAILABLE` or `INTERNAL_ERROR` respectively

#### Scenario: Login disappears during exchange
- **WHEN** the pending session is no longer found after the code exchange
- **THEN** it redirects with `errorCode=TOKEN_EXCHANGE_FAILED`

### Requirement: Logout and response hygiene
`POST {prefix}/logout` SHALL delete every session of the user of the cookie in that application when the cookie authenticates, answer `204` and delete the cookie, also when the cookie is missing or invalid; an unexpected failure SHALL answer `500` with `INTERNAL_ERROR`. Every answer of the router MUST carry `Cache-Control: no-store`, and no answer or log record MAY contain tokens, codes, states, nonces, cookie values or secrets.

#### Scenario: Logout with a session
- **WHEN** a valid cookie is sent to logout
- **THEN** the answer is `204`, the cookie is deleted and all sessions of that user in the application are removed

#### Scenario: Logout without a session
- **WHEN** no cookie is sent
- **THEN** the answer is `204` and the cookie is deleted

#### Scenario: No caching
- **WHEN** any route answers
- **THEN** the header `Cache-Control: no-store` is present
