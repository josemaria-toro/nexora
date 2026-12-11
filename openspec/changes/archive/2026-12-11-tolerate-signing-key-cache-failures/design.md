## Context
`EntraIdClient._signing_key` reads the keys from the cache and `_fetch_keys` replaces them with `remove` and `add`. `BaseCache.add` documents `ConflictError` and `OverflowError`, and `get` documents `TypeCastError`; none is handled today.

## Goals / Non-Goals
Goals:
- Never fail an authentication because of the cache.
- Keep the fixed-message and no-secrets logging rules.

Non-Goals:
- Making the replacement of the keys atomic or changing the cache contract.
- Retrying the cache write.

## Decisions
- `_fetch_keys` wraps `remove` and `add` in `try/except (ConflictError, OverflowError)`, logs the fixed warning "The signing keys could not be cached" and returns the fetched keys.
- `_signing_key` catches `TypeCastError` next to `NotFoundError` and fetches the keys again, as a miss.
- Nothing from the cache error (key, values) is logged.

Deltas: 1 (within the limit of 10).

## Risks / Trade-offs
- While the cache keeps failing, every login fetches the keys from the provider; this is the cost of not failing and is bounded by the provider availability handling already in place.

## Open Questions
None.
