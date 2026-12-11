## Context
`FlatFileLogger` rotates by renaming to `<stem>.<n><suffix>` and never removes files. `BaseLogger.emit` calls `_write` synchronously, so `FlatFileLogger` and `ConsoleLogger` do disk or terminal I/O on the caller's thread.

## Goals / Non-Goals
Goals:
- Bound the number of rotated files, opt-in.
- Let applications move the writing off the calling thread, opt-in, keeping the trace identifiers of the caller.

Non-Goals:
- Retention by age.
- Changing defaults (deleting files or buffering records by surprise).
- Deleting files at start-up or outside the rotated-name pattern.

## Decisions
- `max_files: int | None = None`: `None` keeps every file (no data is ever deleted unless the user asks); an integer >= 1 (not a boolean) is the number of rotated files kept, excluding the active one. After each rotation the files matching `<stem>.<n><suffix>` are sorted by number and the lowest ones beyond the limit are deleted. A deletion failure goes to `handleError` and writing continues.
- `non_blocking: bool = False` in `BaseLoggerOptions`, so it applies to both writers. `emit` still filters and formats on the calling thread (the line needs `Activity.current()`), then puts `(record, line)` on a bounded `queue.Queue` (10 000 records) served by one daemon thread that calls `_write`. A full queue drops the record and reports it through `handleError`; the caller never blocks.
- `QueueHandler`/`QueueListener` is not used because they would format on the listener thread and lose the activity context.
- `flush` waits until the queue is drained; `close` drains it, stops the thread and then releases the destination. A write failure in the thread goes to `handleError`.
- Deltas: 3 (within the limit of 10).

## Risks / Trade-offs
- With `non_blocking` the records may be lost on a hard process crash, and a flooded queue drops records; both are documented and opt-in.
- Default of `max_files` is unlimited, so the disk-filling risk remains until the user configures it.

## Open Questions
None.
