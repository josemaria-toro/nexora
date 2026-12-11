## Why
`BaseRepository` has three weaknesses in its error handling and paging:
- `delete` flushes without a savepoint and without mapping errors, so deleting a row that is still referenced raises a raw `IntegrityError` (its text carries the SQL statement and bound values) and leaves the session needing a rollback (#23).
- `insert` and `update` report every `IntegrityError` as a duplicate, including foreign key, not null and check violations, which misleads clients (#24).
- `select_many` accepts any integer page and sends the offset to the database, so huge values raise unmapped driver errors and deep offsets force costly scans (#25).

## What Changes
- `delete` flushes inside a savepoint and raises `ConflictError` ("is in use") on an integrity violation, keeping the session usable and hiding the values.
- `insert` and `update` raise `ConflictError` only for unique violations; any other integrity violation raises `ArgumentError` without values.
- `select_many` rejects a page above `BaseRepository.MAX_PAGE` with `ArgumentError`.

## Impact
- Affected capability: `persistence` (4 modified requirements).
- Affected code: `nexora/persistence/base_repository.py`, its tests and the project documents.
- Behaviour change: pages above `MAX_PAGE` (10000) now raise `ArgumentError` instead of returning an empty page; non-unique integrity errors no longer raise `ConflictError`.
- Closes #23, #24, #25.
