# cache Specification

## Purpose

Provide an asynchronous cache contract and an in-memory implementation with a bounded size, per-element expiry and a background cleanup of expired elements.

## Requirements

### Requirement: Cache contract
The system SHALL provide `BaseCache`, an abstract class with the asynchronous operations `add`, `set`, `get` and `remove`. A class that does not implement all four operations MUST NOT be instantiable.

#### Scenario: Contract cannot be instantiated
- **WHEN** `BaseCache()` is called directly
- **THEN** `TypeError` is raised

#### Scenario: Incomplete subclass
- **WHEN** a subclass implements only some of the operations and is instantiated
- **THEN** `TypeError` is raised

### Requirement: Validated immutable options
The system SHALL provide `InMemoryCacheOptions` with `max_items`, `default_ttl` and `cleanup_interval`, immutable once created. It MUST raise `ConfigurationError` when `max_items` is below 1 or when `default_ttl` or `cleanup_interval` is not positive, naming the offending field in the message.

#### Scenario: Valid options
- **WHEN** options are created with `max_items=100` and positive durations
- **THEN** the attributes hold the given values

#### Scenario: Invalid values
- **WHEN** `max_items` is 0 or negative, or a duration is zero or negative
- **THEN** `ConfigurationError` is raised mentioning `max_items`, `default_ttl` or `cleanup_interval`

#### Scenario: Immutability
- **WHEN** an attribute of the options is assigned
- **THEN** `FrozenInstanceError` is raised

### Requirement: Contract fulfilment and public exports
The system SHALL export `BaseCache`, `InMemoryCache` and `InMemoryCacheOptions` from `nexora.cache`, and `InMemoryCache` MUST be an instance of `BaseCache`.

#### Scenario: Import from the package
- **WHEN** the three names are imported from `nexora.cache`
- **THEN** the import succeeds and an `InMemoryCache` is an instance of `BaseCache`

### Requirement: Add elements under unique keys
`InMemoryCache.add` SHALL store a value under a key and MUST raise `ConflictError` if the key already holds a live element, leaving the existing element unchanged. A key whose element has expired MAY be added again.

#### Scenario: Add and get
- **WHEN** `add("key", "value")` is called
- **THEN** `get("key", str)` returns `"value"`

#### Scenario: Duplicate live key
- **WHEN** `add` is called with a key that holds a live element
- **THEN** `ConflictError` is raised and `get` still returns the first value

#### Scenario: Expired key reused
- **WHEN** `add` is called with a key whose element has expired
- **THEN** the new element replaces the old one

### Requirement: Time to live and expiry
Each element SHALL expire when its time to live has elapsed, using `default_ttl` when `ttl` is `None`. `add` MUST raise `ValueError` mentioning the time to live when `ttl` is zero or negative, and MUST NOT store the element. An expired element MUST be treated as absent by every operation.

#### Scenario: Default time to live
- **WHEN** an element is added without `ttl` and the clock advances by `default_ttl` minus a little
- **THEN** `get` still returns it, and once the full `default_ttl` has elapsed `get` raises `NotFoundError`

#### Scenario: Own time to live
- **WHEN** an element is added with `ttl=timedelta(seconds=5)` and 5 seconds elapse
- **THEN** `get` raises `NotFoundError`

#### Scenario: Non-positive time to live
- **WHEN** `add` is called with `ttl` of zero or negative
- **THEN** `ValueError` is raised and the key is not stored

### Requirement: Capacity limit
The system SHALL hold at most `max_items` live elements. When the cache is full, `add` MUST first discard expired elements, and if there is still no room it MUST raise the built-in `OverflowError` and keep its existing elements. Rejecting an add MUST NOT scan the elements when none can have expired yet.

#### Scenario: Full cache
- **WHEN** `add` is called on a cache holding `max_items` live elements
- **THEN** `OverflowError` is raised, existing elements remain and the new key is not stored

#### Scenario: Expired elements free room
- **WHEN** the cache is full but one element has expired
- **THEN** `add` succeeds

### Requirement: Typed retrieval
`InMemoryCache.get(key, expected_type)` SHALL return the very same object that was stored when it is an instance of `expected_type`. It MUST raise `NotFoundError` if the key is missing or expired, and `TypeCastError` if the element is not an instance of the expected type, keeping the element stored.

#### Scenario: Same object
- **WHEN** a list is added and retrieved with `get(key, list)`
- **THEN** the returned object is the stored list (identity)

#### Scenario: Missing key
- **WHEN** `get` is called with an unknown key
- **THEN** `NotFoundError` is raised

#### Scenario: Wrong type
- **WHEN** a string is stored and `get(key, int)` is called
- **THEN** `TypeCastError` is raised and `get(key, str)` still returns the string

### Requirement: Element removal
`InMemoryCache.remove(key)` SHALL delete a live element and MUST raise `NotFoundError` if the key is missing or its element has expired.

#### Scenario: Remove existing
- **WHEN** an existing element is removed
- **THEN** a later `get` raises `NotFoundError`

#### Scenario: Remove missing or expired
- **WHEN** `remove` is called with an unknown key or an expired one
- **THEN** `NotFoundError` is raised

### Requirement: Background cleanup lifecycle
`InMemoryCache` SHALL work as an asynchronous context manager: entering starts a periodic background task that removes expired elements every `cleanup_interval`, and exiting stops it leaving no task running. Entering an already started cache MUST raise `ConflictError`.

#### Scenario: Periodic removal
- **WHEN** the cache is started and an element expires
- **THEN** the element is physically removed in a later pass while live elements remain

#### Scenario: Stop leaves no task
- **WHEN** the `async with` block ends
- **THEN** the set of running tasks equals the one before entering

#### Scenario: Double start
- **WHEN** `__aenter__` is called on a cache that is already started
- **THEN** `ConflictError` is raised

### Requirement: Cleanup robustness
The operations MUST behave correctly without the cleanup started. Exiting a cache that is not started MUST do nothing, a stopped cache MAY be started again, and a failing cleanup pass MUST be logged without stopping later passes.

#### Scenario: Restart
- **WHEN** a stopped cache is started again and an element expires
- **THEN** the cleanup removes it

#### Scenario: Idle exit
- **WHEN** `__aexit__` is called on a never-started cache
- **THEN** nothing happens

#### Scenario: Failing pass
- **WHEN** one cleanup pass raises an exception
- **THEN** an error mentioning the failed pass is logged and the next pass still runs

#### Scenario: No cleanup started
- **WHEN** an element expires on a cache that was never started
- **THEN** `get` raises `NotFoundError`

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
