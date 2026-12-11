## Context
This change covers the provider-specific half of `nexora.oauth`: talking to Entra ID over HTTP and exposing the login endpoints. Sessions, cookies and the protecting middleware are covered by `add-oauth-session-management`.

## Goals / Non-Goals
- Goals: describe the observable behaviour of the client, its options and the three routes, including the redirects and error codes.
- Non-Goals: session storage and expiration rules, the session middleware, and the registration of applications in the identity provider.

## Decisions
- `BaseIdentityProviderClient` is an abstract contract (`authorization_url`, `exchange_code`, `refresh`) so the router and middleware do not depend on Entra ID; `EntraIdClient` implements it with `httpx.AsyncClient` and `PyJWT`.
- Security: PKCE with S256, a random state and nonce, `RS256` only, validation of issuer, audience, tenant (`tid`) and required claims, no redirects followed, tenant restricted to a GUID so URLs cannot be steered, fixed error messages without secrets.
- Signing keys are cached in a `BaseCache` per tenant and refetched at most once per `MIN_REFETCH_INTERVAL` (30 s, monotonic clock injectable) when a `kid` is unknown.
- Client secrets are not stored: the application holds a configuration key read with `get_secret`.
- The router is an `APIRouter` subclass; every step uses a short `UnitOfWork` and none is open while calling the provider. The redirect URL is normalized and its origin checked against `ApplicationDomainsRepository`, which prevents open redirects.
- The `error_url` of an application comes from the configuration (trusted) and is assumed correct, so the callback redirects to it without checking its origin against the application domains.
- Every router answer carries `Cache-Control: no-store`; failures after the callback identify the application are redirects to its `error_url`, earlier ones are `400` JSON.
- Options are frozen dataclasses validated in `__post_init__` with `from_configuration` readers.
- Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- With `behind_proxy`, the client address is the last `X-Forwarded-For` entry, which is only safe when the proxy overwrites the header.
- Accepting `http` for `localhost` redirect URIs and return URLs eases development at the cost of a looser rule.
- A failed callback invalidates the pending session, so the user must start a new login.

## Open Questions
None.
