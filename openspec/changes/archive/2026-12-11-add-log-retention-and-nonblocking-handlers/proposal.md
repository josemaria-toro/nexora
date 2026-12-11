## Why
`FlatFileLogger` renames the active file on every rotation but never deletes old files, so a long-running or log-flooded service eventually fills the disk (#14). Both writers also do blocking I/O (write, flush, rotation) on the calling thread, which stalls the event loop when records are logged from coroutines (#35).

## What Changes
- `FlatFileLoggerOptions` gets an optional `max_files` (default `None`, keep everything): after each rotation the oldest rotated files beyond that count are deleted.
- `BaseLoggerOptions` gets an optional `non_blocking` flag (default `False`): when enabled, the line is built on the calling thread and written by one background thread through a bounded queue.
- Documentation (EN/ES) updated.

## Impact
- Capability: `logging`.
- Code: `nexora/logging/` (options, `BaseLogger`, `FlatFileLogger`).
- Backward compatible: both options are optional and default to the previous behaviour.
- Closes #14 and #35.
