## Context

The login start inserts a pending session per request without any bound. The client address (`_client_address`, which honours `behind_proxy`) is already stored in `ip_address`.

## Goals / Non-Goals

**Goals:**
- Bound the unexpired pending logins per client address, with a safe default and a configurable value.
- Answer cleanly (`429`) and log a WARNING without secrets.

**Non-Goals:**
- Per-application or global caps, time-window rate limiting, or a rate limiter for the other endpoints.
- Making the check atomic with the insert.

## Decisions

- **Per address, counted in the database.** The count of `PENDING` rows of the address that have not expired reuses the existing table and needs no new state or cache; it is correct across several processes.
- **Default 30, minimum 1, no way to disable.** Conservative: the limit always applies. 30 tolerates several users behind one NAT within `login_timeout` (10 minutes by default) while bounding the rows per address.
- **Soft limit.** The count and the insert are not atomic, so concurrent requests can exceed the limit by a few; a strict limit would need a lock or serializable transactions and is not worth it here. This is documented.
- **New `RateLimitError`** (code `rate_limit`) raised by the service; the router maps it to `429` `{"errorCode": "TOO_MANY_LOGINS"}` with `Retry-After` set to `login_timeout` in seconds, an upper bound of when a slot frees up.
- **Order in the router.** The check happens after the client and redirect URL validation, so only requests that would create a session count, and before the insert and the cipher operation.
- **Logging.** WARNING with application id, address, pending count and limit; never state, nonce, verifier or binding.
- Addresses that cannot be determined share the `unknown` bucket.
- Deltas: 5 (within the limit of 10): errors (1 added), oauth-sessions (2 modified, 1 added), oauth-entra-id (1 modified).

## Risks / Trade-offs

- Many clients behind one address (NAT, or a proxy without `behind_proxy`) share the limit; it can be raised through the options.
- The `ip_address` is as trustworthy as the `behind_proxy` configuration; a spoofed `X-Forwarded-For` is only honoured when the option is enabled.

## Open Questions

None.
