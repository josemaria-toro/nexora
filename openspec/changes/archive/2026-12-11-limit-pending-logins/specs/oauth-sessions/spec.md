## MODIFIED Requirements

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

### Requirement: Session options
`SessionOptions` SHALL provide defaults (idle 30 minutes, absolute 8 hours, login 10 minutes, refresh window 5 minutes, activity interval 60 seconds, 30 pending logins per address, cookie `__Host-session`, secure, `lax`) and MUST raise `ConfigurationError` for invalid values, including an `activity_interval` above half of `idle_timeout` and a limit below 1. `from_configuration` SHALL read the keys `oauth:session:*` (the limit in `maxPendingLoginsPerAddress`), keeping the default of missing keys.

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

#### Scenario: Limit of pending logins
- **WHEN** `SessionOptions` is built without the limit, with a limit below 1, or `from_configuration` reads `maxPendingLoginsPerAddress`
- **THEN** the default is 30, `ConfigurationError` is raised for a limit below 1, and the configured value is used

## ADDED Requirements

### Requirement: Pending login count by address
`SessionsRepository.count_pending_by_address(ip_address, now)` SHALL return the number of `PENDING` sessions of that IP whose idle and absolute expirations are after `now`.

#### Scenario: Only live pending logins of the address count
- **WHEN** an address has pending sessions, an expired pending one, an active one, and another address has a pending one
- **THEN** the count of the address includes only its unexpired pending sessions
