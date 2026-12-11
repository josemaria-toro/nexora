## MODIFIED Requirements

### Requirement: Signing key cache
`EntraIdClient` SHALL fetch the tenant signing keys from `{authority}/{tenant}/discovery/v2.0/keys`, cache them for `keys_cache_ttl` with a single `BaseCache.set`, and refetch them when a token names an unknown `kid` at most once per `MIN_REFETCH_INTERVAL` (30 seconds) per tenant. An unknown key after that SHALL raise `AuthenticationError`, and a key fetch that fails or returns an unexpected body SHALL raise `IdentityProviderError`. A cache failure MUST NOT fail the validation.

#### Scenario: Keys cached
- **WHEN** two identity tokens signed with the same known key are validated
- **THEN** the keys are fetched once

#### Scenario: Key rotation
- **WHEN** a token names a `kid` not in the cache and the minimum interval has elapsed
- **THEN** the keys are fetched again and the token is validated with the new key

#### Scenario: Unknown key after a fetch
- **WHEN** a token names a `kid` that is not in the keys just fetched
- **THEN** `AuthenticationError` is raised after that single fetch

#### Scenario: Key fetch fails
- **WHEN** the keys endpoint is unreachable, answers `500` or returns a body without a list of keys
- **THEN** `IdentityProviderError` is raised

#### Scenario: Unusable key
- **WHEN** the key of the token cannot be loaded as a signing key
- **THEN** `AuthenticationError` is raised

#### Scenario: Refetch throttled
- **WHEN** unknown `kid` tokens arrive repeatedly within the minimum interval
- **THEN** no new fetch is made and `AuthenticationError` is raised

#### Scenario: Cache write fails
- **WHEN** caching the fetched keys with `set` raises `OverflowError`
- **THEN** the token is validated with the keys just fetched, no error is raised and the previously cached keys are not removed

#### Scenario: Cached element of another type
- **WHEN** the cached keys are not a list
- **THEN** they are treated as a miss and the keys are fetched
