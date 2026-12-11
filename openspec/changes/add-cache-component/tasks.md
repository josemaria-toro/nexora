## 1. Implementation
- [x] 1.1 Implement `BaseCache` in `nexora/cache/base_cache.py`
- [x] 1.2 Implement `InMemoryCacheOptions` with validation
- [x] 1.3 Implement `InMemoryCacheEntry` and `InMemoryCache` (add, get, remove, lazy expiry)
- [x] 1.4 Implement the background cleanup with `__aenter__` and `__aexit__`

## 2. Unit tests
- [x] 2.1 Tests of the contract in `tests/cache/test_base_cache.py`
- [x] 2.2 Tests of the options in `tests/cache/test_in_memory_cache_options.py`
- [x] 2.3 Tests of the operations in `tests/cache/test_in_memory_cache.py`
- [x] 2.4 Tests of the cleanup in `tests/cache/test_in_memory_cache_cleanup.py`

## 3. Public API
- [x] 3.1 Export `BaseCache`, `InMemoryCache`, `InMemoryCacheOptions` with `__all__` in `nexora/cache/__init__.py`
- [x] 3.2 Export `InMemoryCache`, `InMemoryCacheOptions` in `nexora/cache/in_memory/__init__.py`

## 4. Documentation
- [x] 4.1 Document the component in `docs/project.en.md`
- [x] 4.2 Document the component in `docs/project.es.md`
- [x] 4.3 Add a changelog entry
