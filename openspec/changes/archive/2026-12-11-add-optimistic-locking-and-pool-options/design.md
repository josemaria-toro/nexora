## Context
`update` copies the non-null values of a detached model onto the loaded row. Nothing detects that the row changed since the caller read it. `Database` builds the engine with `pool_pre_ping=True` only. Tests run on SQLite and optionally PostgreSQL.

## Goals / Non-Goals
Goals:
- Offer optimistic concurrency without changing models or callers that do not ask for it.
- Let applications bound the pool and the connection wait.

Non-Goals:
- Versioning `BaseModel` for every table, or a statement/query timeout (engine specific; it can be set in the connection string or server side).
- Version checks on `delete`.

## Decisions
- `VersionedModel(BaseModel)` is abstract, in its own file, and declares `version: Mapped[int]` (`NOT NULL`, snake_case singular, as the database guide names columns). `__mapper_args__` is a `declared_attr` returning `{"version_id_col": cls.version}`. SQLAlchemy sets 1 on insert and increments on every UPDATE, with `WHERE version = <loaded>`. No database default: the application owns the value, as for the audit columns.
- `update` compares the received model's `version` with the stored row before copying, so a stale client copy fails fast; when `version` is `None` no comparison is made (conservative: a caller that does not carry the version keeps the previous behaviour). The `version` column is never copied from the model.
- A `StaleDataError` raised by the flush (a concurrent change between load and flush) is mapped to the same `ConflictError("The <Model> was changed by someone else")`, raised `from None`; the session remains usable because the flush is inside the savepoint.
- Options: `pool_size >= 1`, `max_overflow >= 0`, `pool_recycle >= 1` are integers; `pool_timeout` and `connect_timeout` are finite numbers above zero; bools are rejected. `None` means the SQLAlchemy or driver default, and only set values are passed, so SQLite in-memory pools keep working.
- `connect_timeout` goes in `connect_args` under `timeout` for the `asyncpg` and `aiosqlite` drivers and under `connect_timeout` for any other driver.

Deltas: 4 (within the limit of 10).

## Risks / Trade-offs
- Existing tables of a model moved to `VersionedModel` need the `version` column (migrations belong to the application).
- Protection is per call: a client that omits `version` is not protected; the application decides whether it is mandatory.
- The `connect_timeout` mapping covers the supported drivers; other drivers may not accept `connect_timeout`.

## Open Questions
None.
