## MODIFIED Requirements

### Requirement: Cache contract
The system SHALL provide `BaseCache`, an abstract class with the asynchronous operations `add`, `set`, `get` and `remove`. A class that does not implement all four operations MUST NOT be instantiable.

#### Scenario: Contract cannot be instantiated
- **WHEN** `BaseCache()` is called directly
- **THEN** `TypeError` is raised

#### Scenario: Incomplete subclass
- **WHEN** a subclass implements only some of the operations and is instantiated
- **THEN** `TypeError` is raised

### Requirement: Capacity limit
The system SHALL hold at most `max_items` live elements. When the cache is full, `add` MUST first discard expired elements, and if there is still no room it MUST raise the built-in `OverflowError` and keep its existing elements. Rejecting an add MUST NOT scan the elements when none can have expired yet.

#### Scenario: Full cache
- **WHEN** `add` is called on a cache holding `max_items` live elements
- **THEN** `OverflowError` is raised, existing elements remain and the new key is not stored

#### Scenario: Expired elements free room
- **WHEN** the cache is full but one element has expired
- **THEN** `add` succeeds

## ADDED Requirements

### Requirement: Overwrite elements
`InMemoryCache.set` SHALL store a value under a key replacing any element of that key, live or expired, and MUST NOT raise `ConflictError`. It SHALL apply the time to live rules of `add` and the capacity limit only to a key that holds no live element, leaving the existing element unchanged when it fails.

#### Scenario: Replace a live element
- **WHEN** `set` is called with a key that holds a live element
- **THEN** `get` returns the new value

#### Scenario: Set on a full cache
- **WHEN** the cache is full and `set` is called with a key that holds a live element
- **THEN** the value is replaced and no error is raised

#### Scenario: New key on a full cache
- **WHEN** the cache is full of live elements and `set` is called with a new key
- **THEN** `OverflowError` is raised and the existing elements remain

#### Scenario: Non-positive time to live on set
- **WHEN** `set` is called with `ttl` of zero or negative
- **THEN** `ValueError` is raised and the existing element is unchanged

### Requirement: Amortised purge of expired elements
`InMemoryCache` SHALL track a lower bound of the earliest expiry among its elements and MUST NOT scan them while the clock is before that bound. After a scan the bound SHALL be the exact earliest expiry of the remaining elements.

#### Scenario: No rescan while nothing expired
- **WHEN** adds are rejected repeatedly on a cache full of live elements
- **THEN** the elements are scanned at most once, not once per add

#### Scenario: Purge after the earliest expiry
- **WHEN** the clock reaches the earliest expiry of a full cache
- **THEN** the next add scans, discards the expired elements and succeeds
