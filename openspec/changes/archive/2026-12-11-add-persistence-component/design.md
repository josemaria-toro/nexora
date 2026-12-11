## Context
`nexora.persistence` is built on SQLAlchemy 2.x asynchronous APIs. It is used by other components (for example `nexora.configuration`) through a `UnitOfWork` session. Errors come from `nexora.errors` and identifiers from `nexora.core.IdentifierGenerator`. Tests run on in-memory SQLite (simulating a schema through an attached database) and optionally on PostgreSQL when `TEST_POSTGRES_URL` is set; `tests/database.py` provides the helpers `open_engine` and `open_database`.

## Goals / Non-Goals
Goals:
- A uniform model base, a generic repository, a database wrapper and a unit of work.
- Never leak connection strings or row values in errors, reprs or logs.
- The repository never owns the transaction.

Non-Goals:
- Migrations, schema creation, retries, connection settings other than the URL.
- Setting a column to null through `update`.
- Synchronous drivers.

## Decisions
- `BaseModel` is an abstract `DeclarativeBase` with a shared `MetaData` naming convention (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`); the application, not the database, assigns the UUID `id`.
- `BaseRepository[M]` is generic; `__init_subclass__` reads the model from `__orig_bases__` so subclasses only declare `BaseRepository[Model]`. Invalid binding fails at construction with `ConfigurationError`.
- The repository only flushes; commit and rollback belong to the caller (`UnitOfWork`). Insert and update flush inside a savepoint (`begin_nested`) so an `IntegrityError` becomes `ConflictError` while the session stays usable.
- Messages and debug logs name the model, never values or ids of secrets, to avoid data leaks.
- `select_many` always appends `id` as the last ordering key for stable pagination and allows only the page sizes in `PAGE_SIZES`.
- `update` copies non-null columns only (partial update semantics) and refreshes `updated_at`.
- `DatabaseOptions` is a frozen dataclass with `connection_string` excluded from `repr`; validation errors are raised `from None` so SQLAlchemy messages do not repeat the URL.
- `Database` uses `pool_pre_ping=True` and `expire_on_commit=False`, and is an async context manager that disposes the engine.
- `UnitOfWork` holds one session per block, rolls back on error (re-raising it) or on commit failure, and always closes the session; it is reusable after a block.
- The clock is injectable (`Callable[[], datetime]`) for deterministic audit dates.

Deltas: 10 (within the limit of 10).

## Risks / Trade-offs
- `update` cannot null a column, which is a deliberate limitation.
- `insert` with an existing id issues a `session.get` before inserting (an extra query) to give a clear conflict.
- `select_many` runs a count query and a page query separately, so they are not atomic under concurrent writes.

## Open Questions
None.
