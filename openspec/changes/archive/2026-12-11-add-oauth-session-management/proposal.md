## Why
Applications that authenticate users through an external identity provider need server-side sessions: an opaque cookie that maps to a session whose secrets are never stored in the clear, that expires by inactivity and by absolute time, and that refreshes the provider tokens transparently. The `nexora.oauth` component implements this, and this change documents its currently implemented session behaviour.

## What Changes
- Document the models `ApplicationModel`, `ApplicationDomainModel` and `SessionModel`, and the repositories `ApplicationsRepository`, `ApplicationDomainsRepository` and `SessionsRepository`.
- Document `SessionService`: start of a login, activation, authentication by cookie, idle and absolute expiration, token storage, refresh lock and deletion.
- Document `SessionOptions`, `SessionCleanupOptions` and `OAuthSessionMiddlewareOptions` and their `from_configuration` readers.
- Document the `SessionCleanup` background process.
- Document `OAuthSessionMiddleware`, `UserSession` and the `OAuthErrorCode` values it answers with.

## Impact
- Capabilities: `oauth-sessions`
- Affected code: `nexora/oauth/`, `tests/oauth/`
