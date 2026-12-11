## Why

The flat-file and console loggers have several robustness and confidentiality gaps (issues #11, #12, #13). Records containing characters the destination cannot encode are lost, the log directory and file are created with the default umask and follow symbolic links, and a failure listing the directory leaks the open stream or raises a raw `OSError`.

## What Changes

- Control characters and lone surrogates in the message and logger name are already escaped by the merged `escape-control-characters-in-logs` change; the remaining gaps are closed: the file is opened and its size computed with `backslashreplace`, and the console writer escapes characters its stream encoding cannot represent.
- The log directory is created with mode `0o700` and the file with mode `0o600` and opened with `O_NOFOLLOW`, so a symbolic link is never followed.
- A failure listing the directory at start-up closes the stream and raises `ConfigurationError`; a failure listing it during rotation goes to `handleError` and writing continues in the current, still open, file.

## Impact

- Capability: `logging` (3 modified requirements).
- Code: `nexora/logging/flat_file/flat_file_logger.py`, `nexora/logging/console/console_logger.py`, their tests, `docs/project.en.md` and `docs/project.es.md`.
- Closes #11, #12 and #13.
