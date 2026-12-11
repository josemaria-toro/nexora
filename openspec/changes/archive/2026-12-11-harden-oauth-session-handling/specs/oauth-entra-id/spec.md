## MODIFIED Requirements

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

## ADDED Requirements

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
