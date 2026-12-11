## MODIFIED Requirements

### Requirement: Session options
`SessionOptions` SHALL provide defaults (idle 30 minutes, absolute 8 hours, login 10 minutes, refresh window 5 minutes, activity interval 60 seconds, cookie `__Host-session`, secure, `lax`) and MUST raise `ConfigurationError` for invalid values, including an `activity_interval` above half of `idle_timeout`. `from_configuration` SHALL read the keys `oauth:session:*`, keeping the default of missing keys.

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

## ADDED Requirements

### Requirement: Session security events are logged
`SessionService` SHALL log at INFO the activation of a session (session id and subject) and the closing of the sessions of a user (application id, subject and count), and the middleware SHALL log at WARNING a request rejected for an invalid, expired or invalidated cookie, a session of a disabled application and a refresh token rejected by the provider, and trace each authentication at DEBUG. No record MAY contain cookies, tokens or secrets.

#### Scenario: Activation at INFO
- **WHEN** a login completes
- **THEN** an INFO record "Session activated" carries the session id and subject and no cookie or token

#### Scenario: Rejected session at WARNING
- **WHEN** a request carries an unknown cookie, or the session belongs to a disabled application, or its refresh token is rejected
- **THEN** a WARNING is logged without the cookie value
