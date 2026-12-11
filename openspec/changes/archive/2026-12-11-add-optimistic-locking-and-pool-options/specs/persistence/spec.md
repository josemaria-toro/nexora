## ADDED Requirements

### Requirement: Versioned model for optimistic concurrency
The system SHALL provide the abstract `VersionedModel`, a `BaseModel` that adds the non-null integer column `version`, set to 1 on insert and incremented by every update through the SQLAlchemy `version_id_col` mechanism. Models that do not inherit from it MUST NOT get the column or any version check.

#### Scenario: Version column
- **WHEN** a model inherits from `VersionedModel`
- **THEN** its table has the column `version` as an integer with nullable false

#### Scenario: First version
- **WHEN** a versioned model is inserted
- **THEN** its `version` is 1

## MODIFIED Requirements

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
