# persistence Specification

## Purpose

Provide asynchronous database access over SQLAlchemy: a validated database configuration, units of work, a base model with audit columns and a generic repository with pagination.

## Requirements

### Requirement: Base model with common columns and naming convention
The system SHALL provide `BaseModel`, an abstract declarative base whose tables have a UUID primary key `id` and the non-null, timezone-aware columns `created_at` and `updated_at`, each with a column comment. Constraints and indexes MUST be named `pk_`, `fk_`, `uq_`, `ck_` or `ix_` followed by the table and column names.

#### Scenario: Common columns
- **WHEN** a model inherits from `BaseModel`
- **THEN** its table has primary key `id` of UUID type and `created_at` and `updated_at` as `DateTime(timezone=True)` with nullable false

#### Scenario: Common column comments
- **WHEN** a model inherits from `BaseModel`
- **THEN** its columns `id`, `created_at` and `updated_at` have a non-empty comment

#### Scenario: Constraint names
- **WHEN** the table `orders` has a unique column `reference`
- **THEN** the primary key is named `pk_orders` and the unique constraint `uq_orders_reference`

### Requirement: Page container
The system SHALL provide the immutable `Page` with `items`, `page`, `page_size` and `total`, and the properties `total_pages` (total divided by page size, rounded up) and `has_next` (true only when `page` is lower than `total_pages`).

#### Scenario: Total pages and next page
- **WHEN** a `Page` has total 25, page size 10 and page 2
- **THEN** `total_pages` is 3 and `has_next` is true

#### Scenario: Empty and immutable
- **WHEN** a `Page` has total 0
- **THEN** `total_pages` is 0 and `has_next` is false
- **AND** assigning any attribute raises `dataclasses.FrozenInstanceError`

### Requirement: Validated database options
The system SHALL provide the frozen dataclass `DatabaseOptions` that validates on creation and raises `ConfigurationError` when `connection_string` is empty, not a database URL, an unknown driver or a synchronous driver. It SHALL accept the optional `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle` and `connect_timeout`, rejecting invalid values with `ConfigurationError`. The connection string MUST NOT appear in `repr`, `str` or errors.

#### Scenario: Valid asynchronous URL
- **WHEN** `DatabaseOptions("sqlite+aiosqlite://")` is created
- **THEN** `connection_string` returns that value and the pool and timeout options are `None`

#### Scenario: Invalid options
- **WHEN** the string is empty, is `"not a url"`, names an unknown driver, or uses `sqlite+pysqlite`
- **THEN** `ConfigurationError` is raised, its message and `__cause__` contain no part of the URL, and a synchronous driver message mentions "asynchronous"

#### Scenario: Pool and timeout values
- **WHEN** `pool_size` and `pool_recycle` are integers >= 1, `max_overflow` is an integer >= 0, and `pool_timeout` and `connect_timeout` are finite numbers > 0
- **THEN** the values are kept

#### Scenario: Invalid pool and timeout values
- **WHEN** a value is out of those ranges, `nan`, infinite, non-numeric or a bool
- **THEN** `ConfigurationError` is raised

#### Scenario: Secret not represented
- **WHEN** `repr` or `str` is taken of options with a password in the URL
- **THEN** the password, host and database name are absent

### Requirement: Database engine and session factory
The system SHALL provide `Database(options)`, which creates an asynchronous engine without opening a connection, passing it only the pool and timeout options that are set, exposes it as `engine`, and creates independent `AsyncSession` objects with `session()` that stay usable after commit. `dispose()` MUST close the engine connections, and using the database as an async context manager MUST dispose it on exit, including when the block fails.

#### Scenario: New sessions
- **WHEN** `session()` is called twice
- **THEN** two distinct sessions bound to `database.engine` are returned

#### Scenario: Pool options
- **WHEN** `Database` is created with `pool_size`, `max_overflow`, `pool_timeout` and `pool_recycle`
- **THEN** the engine pool uses those values, and without them the SQLAlchemy defaults remain

#### Scenario: Connect timeout
- **WHEN** `connect_timeout` is set
- **THEN** it is passed as `timeout` for asyncpg and aiosqlite and as `connect_timeout` for other drivers

#### Scenario: Objects after commit
- **WHEN** a model is inserted and the session commits
- **THEN** its attributes can still be read

#### Scenario: Disposal
- **WHEN** the database is used in `async with` and the block raises an error
- **THEN** the engine connections are closed and the error propagates

#### Scenario: No secrets in logs
- **WHEN** a `Database` is created with a PostgreSQL URL containing credentials
- **THEN** the debug log says `Database created: backend=postgresql` and neither the logs nor `repr` contain user, password, host or database name

### Requirement: Unit of work transaction scope
The system SHALL provide `UnitOfWork(database)`, an async context manager that opens a session on entry, commits when the block ends without error, and on an error rolls back and lets the error propagate. It MUST always close the session, and the `session` property MUST raise `RuntimeError` when the unit is not in use; entering it while in use MUST raise `RuntimeError`.

#### Scenario: Commit
- **WHEN** a repository inserts a row through `unit.session` and the block ends normally
- **THEN** another session can read the row

#### Scenario: Rollback on error
- **WHEN** the block raises `ValueError` after an insert
- **THEN** the insert is not persisted and the `ValueError` propagates

#### Scenario: Failing commit
- **WHEN** the commit raises an error
- **THEN** the session is rolled back and the error propagates

#### Scenario: State of the unit
- **WHEN** the block has ended, or before it started
- **THEN** reading `session` raises `RuntimeError`, the session is closed, and the unit can be entered again later

#### Scenario: Re-entry while in use
- **WHEN** `__aenter__` is called inside an active block
- **THEN** `RuntimeError` is raised

#### Scenario: Logging
- **WHEN** blocks commit or roll back
- **THEN** debug records "Unit of work committed" or "Unit of work rolled back" are logged without row data

### Requirement: Repository model binding
The system SHALL provide `BaseRepository[M]`, which takes its model from the generic argument of the subclass (kept by further subclasses) and receives an `AsyncSession` and an optional clock returning a UTC `datetime`, defaulting to the system clock. It MUST raise `ConfigurationError` if the class does not state a model or the model has no table name or schema.

#### Scenario: Valid subclass
- **WHEN** `class OrdersRepository(BaseRepository[Order])` is created with a session
- **THEN** the repository is built and a further subclass keeps the model

#### Scenario: Invalid binding
- **WHEN** `BaseRepository` is used directly, or the model has no schema
- **THEN** `ConfigurationError` is raised

### Requirement: Insert models
`BaseRepository.insert(model)` SHALL generate a UUID v7 when the model has no `id`, keep a given `id`, set `created_at` and `updated_at` to the same clock time, flush, and return the model. It MUST raise `ConflictError` when the identifier exists (also in the session) or a unique value is repeated, and `ArgumentError` for any other integrity violation, without values in the message; the session MUST remain usable.

#### Scenario: Generated identifier and dates
- **WHEN** a model without `id` is inserted with a fixed clock
- **THEN** it has a UUID v7 `id` and `created_at` equals `updated_at` equals the clock time

#### Scenario: Given identifier
- **WHEN** a model with an `id` is inserted
- **THEN** that `id` is kept

#### Scenario: Conflict
- **WHEN** a model with an existing `id` or a repeated unique value is inserted
- **THEN** `ConflictError` is raised, its message does not contain the values, and later operations on the session work

#### Scenario: Other integrity violation
- **WHEN** a model that violates a foreign key or a not null constraint is inserted
- **THEN** `ArgumentError` is raised instead of `ConflictError`, its message does not contain the values, and later operations on the session work

#### Scenario: Caller owns the transaction
- **WHEN** the caller rolls back after an insert
- **THEN** `select` of that id raises `NotFoundError`

### Requirement: Select and delete by identifier
`BaseRepository.select(identifier)` SHALL return the model with that identifier, and `delete(target)` SHALL remove the row identified by a UUID or by a model and flush. Both MUST raise `NotFoundError` when the row does not exist, and `delete` MUST raise `ConflictError` without values when the row is still referenced, keeping the session usable. Debug logs MUST name the model and the id but never row values.

#### Scenario: Select missing
- **WHEN** `select` is called with an unknown UUID
- **THEN** `NotFoundError` is raised

#### Scenario: Delete by id or model
- **WHEN** `delete` is called with a UUID or with a model of an existing row
- **THEN** the row is removed and a later `select` raises `NotFoundError`

#### Scenario: Delete missing
- **WHEN** `delete` is called for a missing row
- **THEN** `NotFoundError` is raised

#### Scenario: Delete a referenced row
- **WHEN** `delete` is called for a row that a foreign key still references
- **THEN** `ConflictError` is raised, its message does not contain the values, and later operations on the session work

### Requirement: Paged selection
`BaseRepository.select_many(criteria, page, page_size, order_by=())` SHALL return a `Page` of the models that meet all criteria combined with AND, with the total count, ordered by `order_by` and then by `id` ascending. The page MUST be an integer from 1 to `MAX_PAGE` (10000 by default, not a bool) and the page size one of `PAGE_SIZES` (10, 25, 50, 100); otherwise `ArgumentError` is raised.

#### Scenario: Pagination and filter
- **WHEN** 12 rows exist and page 2 of size 10 is requested without criteria
- **THEN** 2 items ordered by `id` are returned with total 12

#### Scenario: Criteria and ordering
- **WHEN** criteria and `order_by` expressions are given
- **THEN** only matching rows are returned in the requested order, with ties broken by `id`

#### Scenario: No results
- **WHEN** nothing matches or the page is beyond the last one but not above `MAX_PAGE`
- **THEN** the page has no items

#### Scenario: Invalid arguments
- **WHEN** the page is 0, negative, a bool, not an int or above `MAX_PAGE`, or the size is not in `PAGE_SIZES`
- **THEN** `ArgumentError` is raised

### Requirement: Partial update
`BaseRepository.update(model)` SHALL load the row by `model.id`, copy the model's non-null column values except `id`, `created_at`, `updated_at` and `version`, set `updated_at` to the clock time, flush and return the stored row. A versioned model with a stale `version` MUST raise `ConflictError`. It MUST raise `NotFoundError` for a missing row, `ConflictError` for a repeated unique value and `ArgumentError` for any other integrity violation.

#### Scenario: Only non-null values
- **WHEN** a model with a new `status` and `status` null in another field is passed
- **THEN** the new value is stored, null fields keep their stored value, and `updated_at` changes while `created_at` and `id` do not

#### Scenario: Stored instance
- **WHEN** the model passed is the instance already in the session
- **THEN** only `updated_at` is refreshed and it is returned

#### Scenario: Matching version
- **WHEN** a versioned model carries the stored `version`
- **THEN** the update is applied and the stored `version` is incremented

#### Scenario: Stale version
- **WHEN** a versioned model carries a `version` different from the stored one, or the row changes between its load and the flush
- **THEN** `ConflictError` is raised, the row is not changed and the session remains usable

#### Scenario: No version given
- **WHEN** a versioned model with a null `version` is passed
- **THEN** no comparison is made and the update is applied

#### Scenario: Missing row
- **WHEN** the id is unknown or null
- **THEN** `NotFoundError` is raised

#### Scenario: Repeated unique value
- **WHEN** the update repeats a unique value of another row
- **THEN** `ConflictError` is raised

#### Scenario: Other integrity violation
- **WHEN** the update violates a foreign key or a check constraint
- **THEN** `ArgumentError` is raised instead of `ConflictError` and the session remains usable

### Requirement: Versioned model for optimistic concurrency
The system SHALL provide the abstract `VersionedModel`, a `BaseModel` that adds the non-null integer column `version`, with a column comment, set to 1 on insert and incremented by every update through the SQLAlchemy `version_id_col` mechanism. Models that do not inherit from it MUST NOT get the column or any version check.

#### Scenario: Version column
- **WHEN** a model inherits from `VersionedModel`
- **THEN** its table has the column `version` as an integer with nullable false and a non-empty comment

#### Scenario: First version
- **WHEN** a versioned model is inserted
- **THEN** its `version` is 1
