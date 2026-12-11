## Why
`FlatFileLogger._rotate` closes the stream and reopens the file without protection. If the reopen raises `OSError` (permissions, full disk, symlink at the path), the stream keeps pointing at the closed file, every later record fails and the logger never recovers until the process restarts. When the rename fails, the size count is not reset, so every following record retries the rotation. Fixes #59.

## What Changes
- A failed reopen after a rotation is reported through `handleError`, leaves the logger without a stream and the file is reopened lazily on the next record, until it succeeds.
- After a failed rename the size count restarts, so the rotation is retried only after another `max_bytes` have been written.
- The non-blocking handler shares the same write path and is covered.

## Impact
- Code: `nexora/logging/flat_file/flat_file_logger.py`.
- Spec: capability `logging`, requirement "Flat file rotation".
- Docs: changelog (`### Fixed`) in `docs/project.en.md` and `docs/project.es.md`.
