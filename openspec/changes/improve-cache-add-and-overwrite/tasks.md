## 1. Cache contract and implementation
- [ ] 1.1 Add the abstract `set` operation to `BaseCache`
- [ ] 1.2 Implement `InMemoryCache.set` and the expiry lower bound that skips needless purges
- [ ] 1.3 Use `set` in `EntraIdClient._fetch_keys`

## 2. Tests
- [ ] 2.1 Test `set` (insert, replace, expired, full, invalid ttl) and the contract
- [ ] 2.2 Test that a full cache of live elements does not rescan on every add
- [ ] 2.3 Update the Entra ID client cache write tests

## 3. Documentation
- [ ] 3.1 Update both project documents (`BaseCache` diagram and changelog)
