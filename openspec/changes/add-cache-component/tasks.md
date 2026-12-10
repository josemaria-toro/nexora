## 1. Implementation
- [ ] 1.1 Implement `BaseCache` in `nexora/cache/base_cache.py`
- [ ] 1.2 Implement `InMemoryCacheOptions` with validation
- [ ] 1.3 Implement `InMemoryCacheEntry` and `InMemoryCache` (add, get, remove, lazy expiry)
- [ ] 1.4 Implement the background cleanup with `__aenter__` and `__aexit__`

## 2. Unit tests
- [ ] 2.1 Tests of the contract in `tests/cache/test_base_cache.py`
- [ ] 2.2 Tests of the options in `tests/cache/test_in_memory_cache_options.py`
- [ ] 2.3 Tests of the operations in `tests/cache/test_in_memory_cache.py`
- [ ] 2.4 Tests of the cleanup in `tests/cache/test_in_memory_cache_cleanup.py`

## 3. Public API
- [ ] 3.1 Export `BaseCache`, `InMemoryCache`, `InMemoryCacheOptions` with `__all__` in `nexora/cache/__init__.py`
- [ ] 3.2 Export `InMemoryCache`, `InMemoryCacheOptions` in `nexora/cache/in_memory/__init__.py`

## 4. Documentation
- [ ] 4.1 Document the component in `docs/project.en.md`
- [ ] 4.2 Document the component in `docs/project.es.md`
- [ ] 4.3 Add a changelog entry
