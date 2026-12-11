## Why
Applications need an asynchronous key-value cache with expiring elements, behind a contract they can depend on without knowing the implementation. This change retroactively specifies the cache component that already exists.

## What Changes
- Document `BaseCache`, the abstract asynchronous contract with `add`, `get` and `remove`.
- Document `InMemoryCacheOptions`, the validated and immutable options.
- Document `InMemoryCache`: unique keys, per-element time to live, capacity limit, typed retrieval and removal.
- Document the optional background cleanup of expired elements, controlled with `async with`.
- Document the public exports of `nexora.cache`.

## Impact
- Capabilities: `cache`
- Affected code: `nexora/cache/`, `tests/cache/`
