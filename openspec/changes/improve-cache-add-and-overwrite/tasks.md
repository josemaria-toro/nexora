## 1. Cache contract and implementation
- [x] 1.1 Add the abstract `set` operation to `BaseCache`
- [x] 1.2 Implement `InMemoryCache.set` and the expiry lower bound that skips needless purges
- [x] 1.3 Use `set` in `EntraIdClient._fetch_keys`

## 2. Tests
- [x] 2.1 Test `set` (insert, replace, expired, full, invalid ttl) and the contract
- [x] 2.2 Test that a full cache of live elements does not rescan on every add
- [x] 2.3 Update the Entra ID client cache write tests

## 3. Documentation
- [x] 3.1 Update both project documents (`BaseCache` diagram and changelog)
