## MODIFIED Requirements

### Requirement: Login endpoint
`GET {prefix}/login?clientId=&redirectUrl=` SHALL create a pending session, set the browser binding cookie and redirect (`302`) to the provider. The cookie SHALL be `HttpOnly`, `SameSite=Lax`, scoped to `{prefix}/callback` and valid for `login_timeout`. It SHALL answer `400` `INVALID_CLIENT` for a bad client, `400` `INVALID_REDIRECT_URL` for a URL not allowed, and `500` `INTERNAL_ERROR` on an unexpected failure.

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
