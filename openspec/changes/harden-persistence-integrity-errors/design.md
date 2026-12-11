## Context
`BaseRepository` flushes inside a savepoint on insert and update and maps `IntegrityError` to `ConflictError`, but delete does not, and the mapping does not look at the kind of violation. `select_many` validates only that the page is a positive integer. Tests run on SQLite (foreign keys enabled) and optionally PostgreSQL.

## Goals / Non-Goals
Goals:
- Never leak statements or row values from the repository, also on delete.
- Keep the session usable after any mapped integrity error.
- Report a conflict only for unique violations.
- Bound the work a page request can cause.

Non-Goals:
- Keyset pagination, caching or removing the count query.
- Mapping every database error kind to its own exception type.

## Decisions
- A private helper `_is_unique_violation(error)` inspects `error.orig`: SQLSTATE `23505` (`sqlstate`, PostgreSQL drivers) or SQLite extended codes `2067` and `1555` (`sqlite_errorcode`). Anything else is not a unique violation.
- `insert` and `update`: unique violation -> `ConflictError`; any other violation -> `ArgumentError("The <Model> has a value that violates a database constraint")`, raised `from None`.
- `delete` flushes inside `begin_nested()`; any integrity violation -> `ConflictError("The <Model> is in use")` `from None`.
- `update` copies the new values inside the savepoint, because opening a savepoint flushes pending changes outside of it; a failed flush would otherwise leave the session needing a rollback.
- `select_many` raises `ArgumentError` when `page > MAX_PAGE`; `MAX_PAGE` is a class variable (10000) that subclasses may override, which also keeps the offset far below the int64 limit.

Deltas: 4 (within the limit of 10).

## Risks / Trade-offs
- Drivers that expose neither `sqlstate` nor `sqlite_errorcode` are treated as non-unique, so a duplicate would surface as `ArgumentError`; PostgreSQL (asyncpg) and SQLite, the supported backends, are covered.
- Callers that paged beyond 10000 now get an error; they can raise `MAX_PAGE` in a subclass.

## Open Questions
None.
