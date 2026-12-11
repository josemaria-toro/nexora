## Context
Models are declared with SQLAlchemy; `mapped_column(comment=...)` and the `comment` key of `__table_args__` emit `COMMENT ON` statements. Only the applications, application domains and sessions columns have partial comments.

## Goals / Non-Goals
Goals:
- Every table and every column of every model carries a comment, including inherited ones.
- Personal-data columns are identified in their comments.

Non-Goals:
- Changing columns, types, constraints or the data model diagram.
- Commenting test fixture models.

## Decisions
- Comments are literal strings in English; the settings ones are copied from guide section 10.1.
- Table comments go in the `comment` key of the schema dictionary in `__table_args__` (the last element when it is a tuple).
- Personal-data columns end their comment with "Personal data."
- Foreign key columns are commented with the referenced entity and the delete behaviour.
- Deltas: 4 (within the limit of 10): 2 MODIFIED in `persistence`, 1 ADDED in `configuration`, 1 ADDED in `oauth-sessions`.

## Risks / Trade-offs
- Existing deployed schemas need the comments applied through a migration; the library only declares them.

## Open Questions
None.
