## Why
Nexora components that store data (for example the database-backed configuration provider) need one consistent way to define models, connect to a database, run transactions and perform CRUD and paged queries. The `persistence` component already exists; this change records its implemented behaviour as a specification.

## What Changes
- Document `BaseModel`, the declarative base with a UUID primary key, audit timestamps and a constraint naming convention.
- Document `Page`, the immutable paged-result container.
- Document `DatabaseOptions` (validated, secret-safe connection string) and `Database` (async engine and session factory).
- Document `UnitOfWork`, the commit/rollback transaction scope shared by repositories.
- Document `BaseRepository`: model binding, `insert`, `select`, `select_many`, `update` and `delete`, with `NotFoundError`, `ConflictError` and `ArgumentError` semantics.

## Impact
- Capabilities: `persistence`
- Affected code: `nexora/persistence/`, `tests/persistence/`, `tests/database.py`
