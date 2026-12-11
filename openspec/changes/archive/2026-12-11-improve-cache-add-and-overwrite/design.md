## Context
`InMemoryCache.add` calls `_purge_expired` whenever `len(entries) >= max_items`, a full scan every time. `EntraIdClient._fetch_keys` replaces the cached keys with `remove` then `add`.

## Goals / Non-Goals
Goals:
- Make a rejected add on a full cache of live elements O(1).
- Provide an atomic upsert in the contract and use it for the signing keys.

Non-Goals:
- Evicting live elements (the cache keeps rejecting with `OverflowError`).
- Changing the behaviour of `add`, `get` or `remove`.

## Decisions
- `BaseCache.set(key, value, ttl=None)` is abstract with the same `ValueError` and `OverflowError` rules as `add` and no `ConflictError`.
- `InMemoryCache` keeps `_next_expiry`, a lower bound of the smallest `expires_at`: lowered on every store, left untouched on removal (still a valid bound). `_purge_expired` returns at once when `now < _next_expiry`; otherwise it scans, removes the expired entries and recomputes the exact minimum (infinity when empty).
- `set` replaces a live or expired element of the same key without counting it against `max_items`; a new key follows the capacity rule of `add`. A failed `set` leaves the existing element unchanged.
- `EntraIdClient._fetch_keys` uses `set` and only handles `OverflowError`; the old element is never lost before the new one is stored.

Deltas: 5 (within the limit of 10).

## Risks / Trade-offs
- The bound can be lower than the real minimum after removals, which costs at most one extra scan that then tightens it.
- Adding an abstract method breaks third-party subclasses of `BaseCache`; accepted because the contract has no known external implementations.

## Open Questions
None.
