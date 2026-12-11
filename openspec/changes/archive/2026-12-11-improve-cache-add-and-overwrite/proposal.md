## Why
`InMemoryCache.add` scans every entry on each call while the cache is full, even when nothing can have expired, so a burst of adds blocks the event loop in O(max_items) each and still fails (#27). `BaseCache` has no upsert, so refreshing a value needs `remove` followed by `add`, which is unsafe with any non-trivial implementation and can leave the Entra ID signing keys uncached (#28).

## What Changes
- `BaseCache` gets a fourth abstract operation, `set(key, value, ttl)`, that stores a value under a key replacing any live element.
- `InMemoryCache.set` skips the unique-key check but keeps the `max_items` check for new keys.
- `InMemoryCache` remembers a lower bound of the earliest expiry and skips the purge scan while no element can have expired, so a full cache of live elements rejects adds in O(1).
- `EntraIdClient._fetch_keys` replaces `remove` + `add` with a single `set`.

## Impact
- Specs: `cache` (contract, capacity limit, new overwrite and purge requirements) and `oauth-entra-id` (signing key cache).
- Code: `nexora/cache/base_cache.py`, `nexora/cache/in_memory/in_memory_cache.py`, `nexora/oauth/clients/entra_id_client.py`, tests and both project documents.
- Compatibility: `add`, `get` and `remove` behave as before. Third-party `BaseCache` subclasses must now implement `set`.
- Closes #27 and #28.
