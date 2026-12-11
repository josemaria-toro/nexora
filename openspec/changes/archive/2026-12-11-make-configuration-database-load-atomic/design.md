## Context

`DatabaseSource.load` loops over `select_many` pages inside a savepoint. Every page runs a `COUNT` and a `SELECT ... OFFSET/LIMIT` as separate statements, each with its own snapshot under READ COMMITTED.

## Goals / Non-Goals

**Goals:**
- Make the load atomic against concurrent inserts and deletes.

**Non-Goals:**
- Changing the isolation level of the caller's session.
- Changing `BaseRepository.select_many`.

## Decisions

- **One statement.** A single `SELECT` sees one snapshot in every isolation level, and settings are small. It is simpler and cheaper than a REPEATABLE READ transaction, which the source cannot impose on a session owned by the caller.
- **`SettingsRepository.select_all()`** keeps the read inside the repository, ordered by identifier, and also removes the implicit page cap.
- The read still runs in a savepoint, rows are still detached, and errors still carry no values.
- Deltas: 1 (within the limit of 10): configuration (1 modified).

## Risks / Trade-offs

- A very large table is loaded in memory at once; settings tables are expected to hold a few hundred rows.

## Open Questions

None.
