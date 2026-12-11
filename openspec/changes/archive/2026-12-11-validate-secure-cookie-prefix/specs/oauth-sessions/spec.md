## MODIFIED Requirements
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
