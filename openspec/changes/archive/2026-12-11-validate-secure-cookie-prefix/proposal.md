## Why
A cookie named with the `__Host-` or `__Secure-` prefix is silently discarded by browsers unless it is `Secure`. With `cookie_secure=False` and the default name `__Host-session`, the login completes but the cookie is never stored, so the user loops through login with no error (issue #60).

## What Changes
- `SessionOptions` raises `ConfigurationError` when the cookie name starts with `__Host-` or `__Secure-` and `cookie_secure` is false. The message names the option, never the value.
- Tests and the changelog are updated.

## Impact
- Capability `oauth-sessions` (requirement "Session options").
- Code: `nexora/oauth/options/session_options.py`.
- Behaviour change: a configuration with `cookieSecure=false` and a prefixed name (including the default) is now rejected at startup; set a name without the prefix (for example `session`) for local HTTP development.
