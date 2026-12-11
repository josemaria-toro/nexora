## MODIFIED Requirements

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
