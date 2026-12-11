## Context
`_rotate` closes the stream, renames the file and calls `_open()`. An `OSError` from `_open()` escapes with the stream already closed, and a failed rename leaves `_size` unchanged, so the next record rotates again. `_write` is also the method run by the non-blocking background thread, so one fix covers both paths.

## Goals / Non-Goals
Goals:
- Keep the logger usable after a failed reopen and recover without a restart.
- Do not retry a failed rotation on every record.

Non-Goals:
- Retrying the rename or buffering records while the file is unavailable.

## Decisions
- `_stream` becomes optional. `_reopen` opens the file, reads its size and stores the stream; on `OSError` it sets `_stream` to `None` and calls `handleError`.
- `_write` reopens lazily when `_stream` is `None`; if that fails the record is dropped (already reported).
- After a rotation attempt the size count is reset to 0 whether the rename succeeded or not, so a failed rename delays the next attempt by `max_bytes`.
- Pruning only runs when the reopen succeeded.

Deltas: 1 (within the limit of 10).

## Risks / Trade-offs
- Records are lost while the file cannot be reopened; each loss is reported through `handleError`.
- After a failed rename the file can grow up to about twice `max_bytes` before the next attempt.

## Open Questions
None.
