## Context
The `cache` component lives in `nexora/cache/`. It offers an abstract contract (`BaseCache`) and one implementation (`InMemoryCache`) that keeps elements in a dictionary inside a single event loop. Errors come from `nexora.errors` (`ConflictError`, `NotFoundError`, `TypeCastError`, `ConfigurationError`).

## Goals / Non-Goals
Goals:
- A small async contract that applications depend on instead of a concrete cache.
- Correct expiry semantics even when the background cleanup does not run.
- Options that cannot exist in an invalid state.

Non-Goals:
- Thread safety (the cache runs in a single event loop).
- Persistence, eviction policies (LRU and similar), overwriting of live keys.
- Support for parametrised generics such as `list[int]` in `get`.

## Decisions
- `BaseCache` is an `ABC` with three abstract async methods; a subclass missing any of them cannot be instantiated.
- `InMemoryCacheOptions` is a frozen dataclass validated in `__post_init__`, raising `ConfigurationError`.
- `InMemoryCacheEntry` is a frozen dataclass (value, `expires_at`) using the cache clock.
- The clock is injectable (default `time.monotonic`) so tests control time with a fake clock.
- Lazy expiry: every operation discards an expired element it touches, so correctness does not depend on the cleanup task. When the cache is full, `add` purges all expired elements before raising `OverflowError` (the built-in one).
- The cleanup task is an `asyncio` task started in `__aenter__` and cancelled in `__aexit__`; a failing pass is logged and the loop continues.
- Keys are logged, values never are.
- Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- Elements that expire are only freed when touched, purged on a full cache, or cleaned in the background, so memory can be held longer if the cleanup is not started.
- Not thread-safe by design.
- `get` uses `isinstance`, so parametrised generics are not checkable.

## Open Questions
None.
