## Why
Applications need to log users in with Microsoft Entra ID using Authorization Code with PKCE, receive the user back at the frontend and log out, without exposing tokens. The `nexora.oauth` component implements the identity provider client and the HTTP router; this change documents that behaviour on top of the sessions of `add-oauth-session-management`.

## What Changes
- Document the `BaseIdentityProviderClient` contract and its `EntraIdClient` implementation (authorization URL, code exchange, identity token validation, signing keys, refresh).
- Document `EntraIdOptions` and `OAuthRouterOptions`.
- Document `OAuthEntraIDRouter` with `GET /login`, `GET /callback` and `POST /logout`.
- Document the values `IdentityTokens`, `LoginResult` and `UserIdentity`.

## Impact
- Capabilities: `oauth-entra-id`
- Affected code: `nexora/oauth/`, `tests/oauth/`
